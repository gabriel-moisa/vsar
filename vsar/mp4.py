"""Feed timestamped raw video and PCM through a pipe to the distribution's FFmpeg."""
import subprocess
import tempfile

from gi.repository import GLib


def supported():
    try:
        result = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                                capture_output=True, text=True, timeout=4, check=True)
    except (OSError, subprocess.SubprocessError):
        return False
    encoders = {line.split()[1] for line in result.stdout.splitlines()
                if len(line.split()) >= 2}
    return {"libx264", "aac"} <= encoders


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
    def __init__(self, path, fps, seconds=0):
        # Pad on the right/bottom when a selected window has an odd dimension.
        command = [
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "matroska", "-analyzeduration", "100000", "-i", "pipe:0",
            "-map", "0:v:0", "-map", "0:a:0?",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-maxrate", "4M", "-bufsize", "8M", "-g", str(fps * 3),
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
