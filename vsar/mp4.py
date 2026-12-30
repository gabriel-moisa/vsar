"""Feed timestamped raw video and PCM through a pipe to the distribution's FFmpeg."""
from functools import lru_cache
from pathlib import Path
import shutil
import subprocess
import tempfile

from gi.repository import GLib


HARDWARE = {"h264_vaapi": "VA-API", "h264_qsv": "Intel QSV", "h264_nvenc": "NVENC"}
ENCODERS = ("libx264", *HARDWARE)


def video_options(encoder, bitrate=0):
    filters = "pad=ceil(iw/2)*2:ceil(ih/2)*2,format="
    if encoder == "libx264":
        rate = (["-b:v", str(bitrate)] if bitrate else
                ["-crf", "23", "-maxrate", "4M", "-bufsize", "8M"])
        return ["-vf", filters + "yuv420p", "-c:v", encoder, "-preset", "veryfast", *rate]
    # Upload only after the (possibly odd-sized) cropped image is padded.
    va = encoder == "h264_vaapi"
    options = ["-vf", filters + ("nv12,hwupload" if va else "nv12"),
               "-c:v", encoder, "-b:v", str(bitrate or 4000000), "-bf", "0"]
    if not va:
        options += ["-forced-idr" if encoder == "h264_nvenc" else "-forced_idr", "1"]
    return options


@lru_cache(maxsize=4)
def _encoders(binary):
    try:
        result = subprocess.run([binary, "-hide_banner", "-encoders"],
                                capture_output=True, text=True, timeout=4, check=True)
    except (OSError, subprocess.SubprocessError):
        return set()
    return {line.split()[1] for line in result.stdout.splitlines() if len(line.split()) >= 2}


@lru_cache(maxsize=16)
def _probe(binary, encoder, nodes):
    # A compiled-in encoder can still lack a driver or access to a render node.
    if not {encoder, "aac"} <= _encoders(binary):
        return None
    if encoder == "libx264":
        return ()
    candidates = [("-vaapi_device", path) for path in nodes] if encoder == "h264_vaapi" else [()]
    for args in candidates:
        try:
            subprocess.run([binary, "-nostdin", "-v", "error", *args, "-f", "lavfi",
                            "-i", "color=size=640x360:rate=30", "-frames:v", "3",
                            *video_options(encoder), "-f", "null", "-"],
                           capture_output=True, timeout=3, check=True)
        except (OSError, subprocess.SubprocessError):
            continue
        return args
    return None


def backend(encoder):
    binary = shutil.which("ffmpeg")
    if not binary or encoder not in ENCODERS:
        return None
    nodes = tuple(sorted(str(p) for p in Path("/dev/dri").glob("renderD*")))
    return _probe(binary, encoder, nodes)


def segment_options():
    # FFmpeg 4.4 rejects the entire output if movie_timescale is supplied.
    options = "use_editlist=1"
    try:
        details = subprocess.run(["ffmpeg", "-hide_banner", "-h", "muxer=mp4"],
                                 capture_output=True, timeout=3, check=True)
        if b"-movie_timescale " in details.stdout:
            options += ":movie_timescale=48000"
    except (OSError, subprocess.SubprocessError):
        pass
    return options


class Mp4Writer:
    def __init__(self, path, fps, seconds=0, encoder="libx264", bitrate=0):
        args = backend(encoder)
        if args is None:
            raise RuntimeError(f"FFmpeg encoder {encoder} unavailable. Choose another format.")
        command = [
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *args,
            "-f", "matroska", "-analyzeduration", "100000", "-i", "pipe:0",
            "-map", "0:v:0", "-map", "0:a?",
            *video_options(encoder, bitrate), "-g", str(fps * 3),
            "-c:a", "aac", "-b:a", "128k",
        ]
        if seconds:
            command += [
                "-force_key_frames", f"expr:gte(t,n_forced*{seconds})",
                "-bf", "0", "-flags", "+cgop", "-segment_time_delta", str(0.5/fps),
                # Preserve AAC priming and the audio offset of each part.
                "-avoid_negative_ts", "disabled", "-segment_format_options",
                segment_options(), "-f", "segment", "-segment_format", "mp4",
                "-segment_time", str(seconds), "-segment_start_number", "1",
                "-reset_timestamps", "1", path.name,
            ]
        else:
            command += ["-movflags", "+faststart", "-f", "mp4", path.name]
        self.log = tempfile.TemporaryFile()
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=self.log,
                                            cwd=path.parent)
        except OSError:
            self.log.close()
            raise
        self.fd = self.process.stdin.fileno()

    def finish(self, callback, error):
        self.process.stdin.close()
        if error and self.process.poll() is None:
            self.process.terminate()
        deadline = GLib.get_monotonic_time() + (3 if error else 120) * 1_000_000

        def check():
            if self.process.poll() is None:
                if GLib.get_monotonic_time() > deadline:
                    self.process.kill()
                return True
            self.log.seek(0)
            detail = self.log.read(500).decode(errors="replace").strip()
            self.log.close()
            problem = None
            if self.process.returncode:
                problem = f"FFmpeg could not finalize MP4. {detail}"
            callback(error or problem)
            return False

        GLib.timeout_add(50, check)
