"""Read-only discovery, copy recovery, and a bounded rolling replay buffer."""
from collections import deque
from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from .segments import Output
from .i18n import tr


def entries(folder):
    def recordings():
        for item in folder.iterdir():
            if item.is_symlink() or not item.name.startswith(("VSAR-", "Captura-")):
                continue
            children = item.glob("VSAR-*") if item.is_dir() else [item]
            for path in children:
                if path.is_symlink() or not path.is_file():
                    continue
                ext = path.with_suffix("").suffix if path.suffix == ".part" else path.suffix
                if ext in (".webm", ".mkv", ".mp4", ".mka", ".png"):
                    yield path
    if not folder.is_dir():
        return []
    return sorted(recordings(), key=lambda p: p.stat().st_mtime, reverse=True)


def thumbnail(path):
    if path.suffix in (".part", ".mka"):
        return None
    try:
        return subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist",
                               "file,pipe", "-format_whitelist", "matroska,webm,mov,mp4,m4a,3gp,3g2,mj2,png_pipe",
                               "-i", str(path.resolve()), "-frames:v", "1", "-vf",
                               "scale=112:64:force_original_aspect_ratio=decrease",
                               "-f", "image2pipe", "-vcodec", "png", "-"],
                              capture_output=True, check=True, timeout=6).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def remux(folder, kind, extension, inputs, cwd=None):
    """Write a new private file. Never replace the damaged source."""
    prefix = datetime.now().strftime(f"VSAR-{kind}-%Y%m%d-%H%M%S-")
    fd, name = tempfile.mkstemp(prefix=prefix, suffix=f".{extension}.part", dir=folder)
    os.close(fd)
    pending = Path(name)
    target = pending.with_suffix("")
    mux = {"webm": "webm", "mp4": "mp4", "mka": "matroska", "mkv": "matroska"}[extension]
    try:
        result = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y",
                                 "-protocol_whitelist", "file,pipe", *inputs,
                                 "-map", "0:v?", "-map", "0:a?", "-c", "copy",
                                 "-f", mux, str(pending.resolve())], cwd=cwd,
                                capture_output=True, timeout=300)
        if result.returncode or not pending.stat().st_size:
            raise RuntimeError(result.stderr.decode(errors="replace")[-350:] or tr("No playable data"))
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=pts",
                        "-read_intervals", "%+#1", "-of", "csv=p=0", str(pending)],
                       check=True, capture_output=True, timeout=10)
        if not probe.stdout.strip():
            raise RuntimeError(tr("No playable data"))
        if target.exists():
            raise FileExistsError(target)
        pending.rename(target)
        return target
    finally:
        pending.unlink(missing_ok=True)


def recover(path):
    ext = path.with_suffix("").suffix[1:]
    if path.is_symlink() or path.suffix != ".part" or ext not in ("mp4", "mka", "webm", "mkv"):
        raise ValueError("Unsupported recording")
    return remux(path.parent, "Recovered", ext, [
        "-fflags", "+genpts+discardcorrupt", "-f", "mov" if ext == "mp4" else "matroska",
        "-i", str(path.resolve())])


class Replay(Output):
    """Rotate only segments this instance finalized. Snapshots survive rotation."""
    def __init__(self, folder, extension, length):
        if length not in (30, 60, 120):
            raise ValueError("Invalid replay duration")
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise RuntimeError("Replay requires FFmpeg and ffprobe.")
        super().__init__(folder, extension, 2)
        self.length = length
        self.clips = deque()

    def publish(self, part):
        path = super().publish(part)
        self.clips.append(path)
        # Keep one extra segment for a partial last chunk at stop.
        while len(self.clips) > self.length // 2 + 1:
            self.clips.popleft().unlink()
        return path

    def snapshot(self):
        if not self.clips:
            raise RuntimeError("Wait for the first replay segment.")
        # Called on the main loop, before another fragment can be evicted.
        tmp = tempfile.TemporaryDirectory(dir=self.folder.parent, prefix=".vsar-export-")
        try:
            files = []
            for i, path in enumerate(list(self.clips)[-self.length // 2:]):
                dest = Path(tmp.name) / f"clip{i:03d}.{self.extension}"
                try:
                    os.link(path, dest)
                except OSError:
                    shutil.copyfile(path, dest)
                files.append("file " + dest.name)
            (Path(tmp.name) / "list.txt").write_text("\n".join(files) + "\n")
        except Exception:
            tmp.cleanup()
            raise

        def save():
            with tmp as cwd:
                return remux(self.folder.parent, "Replay", self.extension,
                             ["-f", "concat", "-safe", "1", "-i", "list.txt"], cwd)
        return save

    def discard_saved(self):
        for clip in self.clips:
            clip.unlink(missing_ok=True)
        if not any(self.folder.iterdir()):
            self.folder.rmdir()
