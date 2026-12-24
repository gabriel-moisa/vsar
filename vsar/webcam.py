"""Discover Linux cameras without opening them and compose picture-in-picture."""
from dataclasses import dataclass
from pathlib import Path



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


def source(fps=30):
    # Allow raw or motion JPEG cameras. GStreamer negotiates a supported mode.
    modes = [
        f"{format},width={width},height={height},framerate={fps}/1"
        for width, height in ((1280, 720), (640, 480))
        for format in ("image/jpeg", "video/x-raw")
    ]
    for format in ("image/jpeg", "video/x-raw"):
        mode = f"{format},width=(int)[1,1920],height=(int)[1,1080]"
        modes.extend([mode + f",framerate=(fraction)[1/1,{fps}/1]", mode])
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


def branch(primary, layout, fps):
    camera = (source(fps) + " ! videoconvert ! tee name=camsplit "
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
