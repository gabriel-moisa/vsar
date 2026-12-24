"""One private directory per recording, with a stable numeric playback order."""
from datetime import datetime
import os
from pathlib import Path
import tempfile


class Output:
    def __init__(self, folder, extension, seconds):
        if not isinstance(seconds, int) or seconds < 0:
            raise ValueError("Invalid segment length.")
        self.seconds = seconds
        self.extension = extension
        self.count = 0
        self.completed_size = 0
        prefix = datetime.now().strftime("VSAR-%Y%m%d-%H%M%S-")
        if seconds:
            self.folder = Path(tempfile.mkdtemp(prefix=prefix, dir=folder))
            self.temp = self.folder / f"VSAR-%05d.{extension}.part"
        else:
            self.folder = folder
            fd, path = tempfile.mkstemp(prefix=prefix, suffix=f".{extension}.part", dir=folder)
            os.close(fd)
            self.temp = Path(path)

    def path(self, index):
        return self.folder / f"VSAR-{index:05d}.{self.extension}.part"

    def publish(self, part):
        size = part.stat().st_size
        if not size:
            raise OSError("Empty recording segment.")
        target = part.with_suffix("")
        if target.exists():
            raise FileExistsError(f"File already exists at {target}")
        part.rename(target)
        self.count += 1
        self.completed_size += size
        return target

    def advance_ffmpeg(self):
        # The segment muxer closes the previous file before opening the next.
        while self.path(self.count + 2).exists():
            self.publish(self.path(self.count + 1))

    def progress(self):
        if not self.seconds:
            return self.temp.stat().st_size, 1
        pending = list(self.folder.glob("VSAR-*.part"))
        return (self.completed_size + sum(p.stat().st_size for p in pending),
                max(1, self.count + len(pending)))

    def finish(self, error):
        if self.seconds:
            parts = sorted(self.folder.glob("VSAR-*.part"))
        else:
            parts = [self.temp]
        for part in parts:
            if not part.stat().st_size:
                part.unlink()
            elif not error:
                self.publish(part)
        if self.seconds and not self.count and not any(self.folder.iterdir()):
            self.folder.rmdir()
        if error or not self.count:
            error = error or "Empty recording."
            retained = self.folder if self.seconds else self.temp
            if retained.exists():
                error += f" Files retained at {retained}"
            return None, error
        return (self.folder if self.seconds else self.temp.with_suffix("")), None


def continuation_muxer(splitter, muxer):
    """Only the first file in an uninterrupted Opus stream has encoder delay."""
    from gi.repository import Gst

    def on_caps(pad, info):
        event = info.get_event()
        if event.type != Gst.EventType.CAPS:
            return Gst.PadProbeReturn.OK
        # The OpusHead pre-skip is a little-endian uint16 at byte 10.
        # PyGObject cannot read the streamheader GstValueArray on older PyGObject
        # stacks, so use GStreamer's own serialized representation.
        caps = event.parse_caps().to_string()
        header = caps.find(b"OpusHead".hex())
        if not caps.startswith("audio/x-opus") or header < 0:
            return Gst.PadProbeReturn.OK
        pos = header + 20
        if caps[pos:pos+4] == "0000":
            return Gst.PadProbeReturn.OK
        replacement = Gst.Caps.from_string(caps[:pos] + "0000" + caps[pos+4:])
        if replacement and pad.send_event(Gst.Event.new_caps(replacement)):
            return Gst.PadProbeReturn.DROP
        return Gst.PadProbeReturn.OK

    def new_pad(element, pad):
        if pad.name.startswith("audio"):
            pad.add_probe(Gst.PadProbeType.EVENT_DOWNSTREAM, on_caps)

    muxer.connect("pad-added", new_pad)
