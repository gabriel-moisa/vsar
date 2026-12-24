"""Discover Linux cameras without opening them and compose picture-in-picture."""
from dataclasses import dataclass
from pathlib import Path
import os
import re
import shutil
import subprocess
import time


def devices(sysroot=Path("/sys/class/video4linux"), udev=Path("/run/udev/data")):
    cameras = {}
    for node in sorted(sysroot.glob("video[0-9]*"), key=lambda p: int(p.name[5:])):
        try:
            name = (node / "name").read_text().strip()
            number = (node / "dev").read_text().strip()
            try:
                props = (udev / ("c" + number)).read_text().splitlines()
            except OSError:
                props = []
            caps = next((p for p in props if p.startswith("E:ID_V4L_CAPABILITIES=")), None)
            if caps is not None and ":capture:" not in caps:
                continue
            if caps is None and (node / "index").read_text().strip() != "0":
                continue
            cameras["/dev/" + node.name] = f"{name} · {node.name}"
        except OSError:
            continue
    return cameras


def issue():
    from .media import missing_elements
    missing = missing_elements("v4l2src", "decodebin", "jpegdec", "videoscale",
                               "tee", "gdkpixbufsink", "compositor")
    if missing:
        return "Missing camera plugins — " + ", ".join(missing)
    return None


# V4L2 advertises discrete and continuous intervals. Only offer exact matches
# in the manual picker. Automatic negotiation also supports continuous modes.
FORMATS = {"MJPG": "image/jpeg", "YUYV": "video/x-raw,format=YUY2",
           "NV12": "video/x-raw,format=NV12", "GREY": "video/x-raw,format=GRAY8"}


def parse_modes(text):
    modes = {}
    fmt = size = None
    for line in text.splitlines():
        if match := re.search(r"\[\d+\]: '([^']+)'", line):
            fmt = match[1]
            size = None
        elif match := re.search(r"Size: Discrete (\d+)x(\d+)", line):
            size = tuple(map(int, match.groups()))
        elif fmt in FORMATS and size and (match := re.search(r"\(([0-9.]+) fps\)", line)):
            rate = float(match[1])
            if rate in (15, 30, 60):
                modes.setdefault(int(rate), {}).setdefault(size, set()).add(fmt)
    return modes


def _control(device, *args):
    return subprocess.check_output(
        ["v4l2-ctl", "-d", device, *args], stderr=subprocess.DEVNULL, text=True,
        errors="replace", timeout=2, env={**os.environ, "LC_ALL": "C"})


def capabilities(device):
    if not device or not shutil.which("v4l2-ctl"):
        return {}, False
    try:
        text = _control(device, "--list-formats-ext", "--list-ctrls")
    except (OSError, subprocess.SubprocessError):
        return {}, False
    return parse_modes(text), "exposure_dynamic_framerate " in text


class FixedRate:
    """Temporarily prevent auto-exposure from lowering the camera rate."""
    def __init__(self, path):
        self.path = path
        self.original = None

    def enable(self):
        try:
            if _control(self.path, "-C", "exposure_dynamic_framerate").strip().endswith(": 1"):
                self.original = os.stat(self.path)
                _control(self.path, "-c", "exposure_dynamic_framerate=0")
        except (OSError, subprocess.SubprocessError) as exc:
            self.restore()
            raise RuntimeError("Could not lock the camera rate. Turn off Fixed frame rate.") from exc

    def restore(self):
        if self.original is None:
            return True
        try:
            if not os.path.samestat(self.original, os.stat(self.path)):
                return False
            _control(self.path, "-c", "exposure_dynamic_framerate=1")
            return True
        except (OSError, subprocess.SubprocessError):
            return False
        finally:
            self.original = None


class InputRate:
    """Measure camera buffers upstream of frame duplication and conversion."""
    def __init__(self, camera):
        from .media import Gst
        self.start = None
        self.count = 0
        self.rate = None
        self.last = None
        self.gaps = 0
        camera.get_static_pad("src").add_probe(Gst.PadProbeType.BUFFER, self._buffer)

    def _buffer(self, pad, info):
        from .media import Gst
        seq = info.get_buffer().offset
        if seq != Gst.BUFFER_OFFSET_NONE:
            if self.last is not None and seq > self.last + 1:
                self.gaps += seq - self.last - 1
            self.last = seq
        now = time.monotonic()
        if self.start is None:
            self.start = now
        else:
            self.count += 1
            if now - self.start >= 1:
                self.rate = self.count / (now - self.start)
                self.count = 0
                self.start = now
        return Gst.PadProbeReturn.OK


def source(fps=30, resolution=None):
    # Allow raw or motion JPEG cameras. GStreamer negotiates a supported mode.
    modes = [
        f"{format},width={width},height={height},framerate={fps}/1"
        for width, height in ((1280, 720), (640, 480))
        for format in ("image/jpeg", "video/x-raw")
    ]
    for format in ("image/jpeg", "video/x-raw"):
        mode = f"{format},width=(int)[1,1920],height=(int)[1,1080]"
        modes.extend([mode + f",framerate=(fraction)[1/1,{fps}/1]", mode])
    if resolution:
        width, height, formats = resolution
        modes = [f"{caps},width={int(width)},height={int(height)},framerate={fps}/1"
                 for fmt, caps in FORMATS.items() if fmt in formats]
        if not modes:
            raise ValueError("Unsupported webcam format.")
    return ('v4l2src name=camera do-timestamp=true ! capsfilter caps="' +
            ";".join(modes) + '" ! decodebin')


@dataclass
class Layout:
    x: float = 0.96
    y: float = 0.94
    scale: float = 0.25
    frame: tuple = (640, 360)
    camera: tuple = (640, 360)

    def rect(self, width, height):
        cw, ch = self.camera
        factor = min(width * self.scale / cw, height * 0.75 / ch)
        w, h = max(1, round(cw * factor)), max(1, round(ch * factor))
        return round((width - w) * self.x), round((height - h) * self.y), w, h

    def apply(self, mixer):
        x, y, w, h = self.rect(*self.frame)
        pad = mixer.get_static_pad("sink_1")
        pad.set_properties(width=w, height=h, xpos=x, ypos=y)


def branch(primary, layout, fps, resolution=None):
    # Keep the RGB preview from negotiating RGB directly with jpegdec.
    # GStreamer 1.20 can fail to decode MJPEG in that conversion path.
    camera = (source(fps, resolution) +
              " ! videoconvert ! video/x-raw,format=I420 ! tee name=camsplit "
              "camsplit. ! queue leaky=downstream max-size-buffers=1 ! videoscale "
              "! video/x-raw,width=320,pixel-aspect-ratio=1/1 ! videoconvert "
              "! video/x-raw,format=RGB ! gdkpixbufsink name=monitor sync=false "
              "post-messages=false async=false camsplit. ! queue")
    if layout is None:
        return camera
    return (primary + " ! videoconvert ! picture.sink_0 " + camera +
            " ! videoconvert ! picture.sink_1 "
            "compositor name=picture sink_1::zorder=1 sink_1::width=1 sink_1::height=1 "
            f"! video/x-raw,framerate={fps}/1")


def configure(pipeline, device, layout):
    from .media import Gst
    select_device(pipeline, device)
    if layout is None:
        return
    mixer = pipeline.get_by_name("picture")

    def dimensions(pad, info, key):
        event = info.get_event()
        if event.type == Gst.EventType.CAPS:
            caps = event.parse_caps().get_structure(0)
            setattr(layout, key, (caps.get_value("width"), caps.get_value("height")))
            layout.apply(mixer)
        return Gst.PadProbeReturn.OK

    for index, key in enumerate(("frame", "camera")):
        mixer.get_static_pad(f"sink_{index}").add_probe(
            Gst.PadProbeType.EVENT_DOWNSTREAM, dimensions, key)


def select_device(pipeline, device):
    pipeline.get_by_name("camera").set_property("device", device)
