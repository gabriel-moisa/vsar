"""Local screen recording. Screens are selected exclusively via the portal."""

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
from threading import Thread

import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gst

from . import mp4, webcam
from .packages import package
from .library import Replay
from .segments import Output, continuation_muxer

Gst.init(None)
RESERVE = 512 * 1024**2


@dataclass(frozen=True)
class Profile:
    title: str
    extension: str
    mux: str
    encoder: str
    audio_bitrate: int

    @property
    def ffmpeg(self):
        return self.encoder in mp4.ENCODERS


VP9 = "vp9enc deadline=1 lag-in-frames=0 cpu-used=7 row-mt=true tile-columns=2"
VP8 = "vp8enc deadline=1 cpu-used=6 target-bitrate=0 bits-per-pixel=0.085"
PROFILES = (
    Profile("WebM · VP9 compact", "webm", "webmmux", VP9 + " target-bitrate=1600000", 96000),
    Profile("WebM · VP8", "webm", "webmmux", VP8, 128000),
    Profile("MP4 · H.264 + AAC", "mp4", "matroskamux", "libx264", 128000),
    Profile("MKV · VP8", "mkv", "matroskamux", VP8, 128000),
    Profile("MP4 · VP9", "mp4", "mp4mux", VP9 + " target-bitrate=3200000", 128000),
    *(Profile(f"MP4 · H.264 · {title}", "mp4", "matroskamux", encoder, 128000)
      for encoder, title in mp4.HARDWARE.items()),
)


AUDIO_PROFILES = (
    Profile("WebM · Opus", "webm", "webmmux", "opusenc", 96000),
    Profile("MKA · FLAC", "mka", "matroskamux", "flacenc", 0),
)


def available_audio_profiles():
    return [p for p in AUDIO_PROFILES
            if not missing_elements(p.mux, p.encoder, "filesink", "queue")
            and (p.encoder != "flacenc" or not missing_elements("flacparse"))]


def missing_elements(*names):
    return [name for name in names if Gst.ElementFactory.find(name) is None]


def profile_issue(profile):
    required = [profile.mux, "videorate", "videoconvert", "queue"]
    if profile.ffmpeg:
        required.append("fdsink")
        if mp4.backend(profile.encoder) is None:
            if profile.encoder in mp4.HARDWARE:
                return "Optional hardware encoder unavailable."
            return "Requires FFmpeg with libx264 and AAC."
    else:
        required += [profile.encoder.split()[0], "filesink", "opusenc"]
    if profile.mux == "mp4mux":
        required += ["capssetter"]
    missing = missing_elements(*required)
    if missing:
        base = {"videorate", "videoconvert", "opusenc"}
        core = {"queue", "fdsink", "filesink"}
        packages = {package("gstreamer1.0-plugins-base", "gst-plugins-base") if element in base else
                    package("libgstreamer1.0-0", "gstreamer") if element in core else
                    package("gstreamer1.0-plugins-good", "gst-plugins-good") for element in missing}
        return f"Missing {', '.join(missing)}. Check {', '.join(sorted(packages))}."
    if profile.mux == "mp4mux":
        mux = Gst.ElementFactory.find(profile.mux)
        for media in ("video/x-vp9", "audio/x-opus"):
            if not mux.can_sink_any_caps(Gst.Caps.from_string(media)):
                return f"mp4mux does not support {media}."
    return None


def available_profiles():
    return [profile for profile in PROFILES if not profile_issue(profile)]


def check_space(folder):
    folder.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(folder).free
    if free < RESERVE:
        raise RuntimeError("Low disk space. Choose a folder with at least 512 MiB free.")
    return free - RESERVE


def clock_legacy_screen(pad, info):
    # PipeWire 0.3.48 may report both timestamps as zero on every frame.
    # videorate can recover PTS alone, leaving matroskamux waiting on DTS
    # and blocking audio. Stamp those raw frames before the first queue.
    buf = info.get_buffer()
    if buf.pts == 0 and buf.dts == 0:
        now = pad.get_parent_element().get_current_running_time()
        if now != Gst.CLOCK_TIME_NONE:
            buf.pts = now
            buf.dts = Gst.CLOCK_TIME_NONE
    return Gst.PadProbeReturn.OK


def configure_screen(pipeline, remote):
    fd, node, serial = remote
    source = pipeline.get_by_name("screen")
    source.set_property("fd", fd)
    # With older PipeWire plugins the producer can run out of reusable
    # buffers during repeated captures. Release each input frame promptly.
    factory = source.get_factory()
    if source.find_property("always-copy") and not factory.check_version(1, 2, 0):
        source.set_property("always-copy", True)
    if not factory.check_version(1, 0, 0):
        source.get_static_pad("src").add_probe(Gst.PadProbeType.BUFFER, clock_legacy_screen)
    # Portal versions before v6 only return the node ID.
    if serial is not None and source.find_property("target-object"):
        source.set_property("target-object", str(serial))
    else:
        source.set_property("path", str(node))
    if source.find_property("keepalive-time"):
        source.set_property("keepalive-time", 250)


class Preview:
    """Take a single frame from the authorized monitor, in memory only."""
    def __init__(self, remote, ready, failed):
        self.ready, self.failed = ready, failed
        self.pipeline = Gst.parse_launch(
            "pipewiresrc name=screen num-buffers=1 ! videoconvert ! "
            "video/x-raw,format=RGB ! gdkpixbufsink name=preview sync=false")
        configure_screen(self.pipeline, remote)
        self.bus = self.pipeline.get_bus()
        self.bus.add_signal_watch()
        self.listener = self.bus.connect("message", self._message)

    def start(self):
        if self.pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            self.failed("Could not load a screen preview.")

    def _message(self, bus, message):
        if message.type == Gst.MessageType.ERROR:
            self.failed(message.parse_error()[0].message)
        elif message.type == Gst.MessageType.EOS:
            pixbuf = self.pipeline.get_by_name("preview").get_property("last-pixbuf")
            if pixbuf:
                self.ready(pixbuf.copy())
            else:
                self.failed("No preview frame available.")

    def close(self):
        self.bus.disconnect(self.listener)
        self.bus.remove_signal_watch()
        self.pipeline.set_state(Gst.State.NULL)


def guard_final_frame(rate):
    """Suppress only a repeat of the last delivered frame during EOS flush.

    Some videorate versions emit the final frame both before and during
    EOS. A repeat at an exact MP4 boundary can open a one-frame segment.
    Keep the previous memory alive so its address cannot be recycled.
    """
    ending = False
    previous = None

    def event(pad, info):
        nonlocal ending
        if info.get_event().type == Gst.EventType.EOS:
            ending = True
        return Gst.PadProbeReturn.OK

    def frame(pad, info):
        nonlocal previous
        buffer = info.get_buffer()
        memory = buffer.peek_memory(0) if buffer.n_memory() == 1 else None
        if ending and memory is not None and memory == previous:
            return Gst.PadProbeReturn.DROP
        previous = memory
        return Gst.PadProbeReturn.OK

    rate.get_static_pad("sink").add_probe(Gst.PadProbeType.EVENT_DOWNSTREAM, event)
    rate.get_static_pad("src").add_probe(Gst.PadProbeType.BUFFER, frame)


def skip_flac_header(pad, info):
    # flacparse already supplies these headers through the negotiated caps.
    # Older splitmuxsink releases reject untimed buffers on the reference pad.
    buf = info.get_buffer()
    if buf.pts == Gst.CLOCK_TIME_NONE and buf.has_flags(Gst.BufferFlags.HEADER):
        return Gst.PadProbeReturn.DROP
    return Gst.PadProbeReturn.OK


def build_pipeline(output, fps, devices, remote, region, profile, camera=None, layout=None, resolution=None,
                   *, separate=False, bitrate=0, overlay=None):
    if fps not in (15, 30, 60):
        raise ValueError("Invalid frame rate")
    if bitrate and (type(bitrate) is not int or not 250000 <= bitrate <= 50000000):
        raise ValueError("Invalid video bitrate.")
    separate = separate and len(devices) == 2
    threads = min(8, os.cpu_count() or 2)
    crop = ""
    if region:
        width, height, x, y, w, h = region
        if not (0 <= x < x+w <= width and 0 <= y < y+h <= height):
            raise ValueError("The selected area exceeds the display bounds.")
        # Fail negotiation if the monitor resolution changes after selection.
        crop = (f"! video/x-raw,width={width},height={height} "
                f"! videocrop left={x} top={y} right={width-x-w} bottom={height-y-h} ")
    # mp4mux requires explicit chroma and bit depths for VP9. The encoder
    # input is always 8-bit I420, but vp9enc does not propagate those fields.
    caps = ""
    if profile.mux == "mp4mux":
        caps = ('! capssetter caps="video/x-vp9,chroma-format=(string)4:2:0,'
                'bit-depth-luma=(uint)8,bit-depth-chroma=(uint)8" ')
    video_pad = "video_0"
    audio_only = profile in AUDIO_PROFILES
    if audio_only and (not devices or camera or region):
        raise ValueError("Select system audio or a microphone for audio-only capture.")
    if output.seconds and not profile.ffmpeg and missing_elements("splitmuxsink"):
        raise ValueError(f"Auto split requires {package('gstreamer1.0-plugins-good', 'gst-plugins-good')}.")
    if profile.ffmpeg:
        # One timestamped stream in memory, no intermediate recording on disk.
        sink = "matroskamux streamable=true name=mux ! fdsink name=file sync=false"
        # Avoid doubling the raw bandwidth for aligned webcam frames.
        aligned = camera and layout is None and resolution and not any(i % 4 for i in resolution[:2])
        video = "video/x-raw,format=I420" if aligned else "video/x-raw,format=BGR"
        audio_output = "audio/x-raw,format=S16LE,channels=2,rate=48000"
    else:
        if output.seconds:
            video_pad = "video"
            sink = (f"splitmuxsink name=mux async-finalize=true muxer-factory={profile.mux} "
                    f"max-size-time={output.seconds * Gst.SECOND}")
            if not audio_only:
                sink += " send-keyframe-requests=true"
            if profile.mux in ("webmmux", "matroskamux"):
                sink += ' muxer-properties="properties,offset-to-zero=true"'
        else:
            sink = f"{profile.mux} name=mux ! filesink name=file sync=false"
        if not audio_only:
            encoder = profile.encoder
            if bitrate:
                encoder = " ".join(opt for opt in encoder.split()
                                   if not opt.startswith(("target-bitrate=", "bits-per-pixel=")))
                encoder += f" target-bitrate={bitrate}"
            video = (f"video/x-raw,format=I420 ! {encoder} threads={threads} "
                     f"keyframe-max-dist={fps*3} {caps}")
        if profile.encoder == "flacenc":
            audio_output = "audio/x-raw,format=S16LE,channels=2,rate=48000 ! flacenc ! flacparse"
        else:
            audio_output = f"audio/x-raw,channels=2 ! opusenc bitrate={profile.audio_bitrate}"
    launch = [sink]
    if not audio_only:
        primary = ("pipewiresrc name=screen do-timestamp=true ! queue max-size-buffers=4 "
                   f"max-size-bytes=0 {crop}")
        if camera:
            primary = webcam.branch(primary, layout, fps, resolution)
        # A camera can take a second to start. Avoid manufacturing a burst
        # of duplicate frames for that time when there is no audio clock.
        skip = "skip-to-first=true" if camera and layout is None and not devices else ""
        if overlay:
            primary += overlay.pipeline()
        launch.append(f"{primary} ! identity name=video_time single-segment=true ! videorate name=rate {skip} "
                      f"! video/x-raw,framerate={fps}/1 ! videoconvert ! {video} ! queue ! mux.{video_pad}")
    if devices:
        # A pause can cut through a mixer buffer on either track. After the
        # paused interval is removed, fill residual gaps with silence so the
        # encoded samples stay on the video timeline across repeated pauses.
        audio_output = "audiorate tolerance=1000000 ! " + audio_output
        if not separate:
            launch.append("audiomixer name=mix ! identity name=audio_time single-segment=true "
                          f"! {audio_output} ! queue ! mux.audio_0")
        meters = not missing_elements("level")
        for idx in range(len(devices)):
            level = f"level name=meter{idx} interval=100000000 ! " if meters else ""
            audio = f"pulsesrc name=audio{idx} client-name=VSAR provide-clock=false"
            dest = "mix."
            if separate:
                # Regularize each source independently, even when it is muted.
                dest = (f"audiomixer name=track{idx} ! identity name=track_time{idx} single-segment=true "
                        f"! {audio_output} ! queue ! mux.audio_{idx}")
            launch.append(f"{audio} ! queue ! audioconvert ! audioresample "
                          f"! audio/x-raw,format=S16LE,channels=2,rate=48000 "
                          f"! volume name=gain{idx} ! {level}{dest}")

    pipeline = Gst.parse_launch(" ".join(launch))
    if overlay and not audio_only:
        overlay.connect(pipeline)
    if output.seconds and not audio_only:
        guard_final_frame(pipeline.get_by_name("rate"))
    if not profile.ffmpeg:
        if output.seconds:
            if profile.encoder == "flacenc":
                for idx in range(2 if separate else 1):
                    pipeline.get_by_name("mux").get_static_pad(f"audio_{idx}").add_probe(
                        Gst.PadProbeType.BUFFER, skip_flac_header)
            else:
                pipeline.get_by_name("mux").connect("muxer-added", continuation_muxer)
            pipeline.get_by_name("mux").connect(
                "format-location", lambda mux, index: str(output.path(index + 1)))
        else:
            pipeline.get_by_name("file").set_property("location", str(output.temp))
    if not audio_only and (not camera or layout is not None):
        configure_screen(pipeline, remote)
    if camera:
        webcam.configure(pipeline, camera, layout)
    configure_audio(pipeline, devices)
    return pipeline


def configure_audio(pipeline, devices):
    for idx, device in enumerate(devices):
        # Timestamp live audio against the same running clock as the video.
        # A discontinuity in pulsesrc's default skew correction can jump by
        # millions of seconds and make audiomixer fill the gap with silence.
        pipeline.get_by_name(f"audio{idx}").set_properties(
            device=device, slave_method="re-timestamp")
        if len(devices) > 1 and pipeline.get_by_name("mix"):
            pipeline.get_by_name("mix").get_static_pad(f"sink_{idx}").set_property(
                "volume", 0.7)


class Recording:
    def __init__(self, folder, fps, devices, remote, started, finished,
                 region=None, profile=PROFILES[0], segment_seconds=0, camera=None, layout=None,
                 resolution=None, fixed_rate=False, on_level=None, *, separate=False,
                 bitrate=0, overlay=None, replay=0):
        self.on_level = on_level
        self.paused = False
        self.resume_time = 0
        self.removed_time = 0
        self.gates = {}
        self.started, self.finished = started, finished
        check_space(folder)
        if replay and (profile.extension != "webm" or segment_seconds):
            raise ValueError("Replay needs WebM and Single file.")
        self.output = (Replay(folder, profile.extension, replay) if replay else
                       Output(folder, profile.extension, segment_seconds))
        self.writer = self.input_rate = None
        self.rate_lock = webcam.FixedRate(camera) if camera and fixed_rate else None
        self.restore_failed = False
        screen = profile not in AUDIO_PROFILES and (not camera or layout is not None)
        self.sources = ["screen"] if screen else []
        if camera:
            self.sources.append("camera")
        self.sources.extend(f"audio{i}" for i in range(len(devices)))
        try:
            self.pipeline = build_pipeline(self.output, fps, devices, remote, region, profile,
                                           camera, layout, resolution, separate=separate,
                                           bitrate=bitrate, overlay=overlay)
            if camera:
                self.input_rate = webcam.InputRate(self.pipeline.get_by_name("camera"))
            if profile.ffmpeg:
                self.writer = mp4.Mp4Writer(self.output.temp, fps, segment_seconds, profile.encoder, bitrate)
                self.pipeline.get_by_name("file").set_property("fd", self.writer.fd)
        except Exception:
            self.output.finish("Recording did not start.")
            raise
        self.bus = self.pipeline.get_bus()
        self.bus.add_signal_watch()
        self.listener = self.bus.connect("message", self._message)
        self.playing = False
        self.stopping = False

    def start(self):
        if self.rate_lock:
            try:
                self.rate_lock.enable()
            except RuntimeError as exc:
                self.finish(str(exc))
                return
        if self.pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            self.finish("Could not start recording. Check the selected sources.")

    def _message(self, bus, message):
        if message.type == Gst.MessageType.ERROR:
            error, debug = message.parse_error()
            self.finish(error.message)
        elif message.type == Gst.MessageType.ELEMENT:
            event = message.get_structure()
            if event and event.get_name() == "level" and self.on_level and not self.paused:
                peaks = event.get_value("peak")
                if peaks:
                    self.on_level(int(message.src.get_name()[5:]), max(peaks))
            elif event and event.get_name() == "splitmuxsink-fragment-closed":
                try:
                    self.output.publish(Path(event.get_string("location")))
                except OSError as exc:
                    self.finish(str(exc))
        elif message.type == Gst.MessageType.EOS:
            self.finish()
        elif message.type == Gst.MessageType.STATE_CHANGED and message.src == self.pipeline:
            _, state, _ = message.parse_state_changed()
            if state == Gst.State.PLAYING and not self.playing:
                self.playing = True
                self.started()

    def elapsed(self):
        now = self.paused_at if self.paused else self.pipeline.get_current_running_time()
        if now == Gst.CLOCK_TIME_NONE:
            return 0.0
        return max(0, now - self.removed_time) / Gst.SECOND

    def set_volume(self, index, gain, mute):
        if self.pipeline is not None:
            element = self.pipeline.get_by_name(f"gain{index}")
            if element:
                element.set_properties(volume=min(2.0, max(0.0, gain)), mute=bool(mute))

    def _gate(self, pad, info):
        # A live source may still have pre-resume buffers queued. Do not
        # forward them even when the GUI has already returned to recording.
        if self.paused or info.get_buffer().pts < self.resume_time:
            return Gst.PadProbeReturn.DROP
        self.gates.pop(pad, None)
        return Gst.PadProbeReturn.REMOVE

    def set_paused(self, paused):
        if not self.playing or self.pipeline is None or self.stopping or self.paused == paused:
            return False
        # Keep the portal and device clocks running. Drop raw media before
        # videorate and the encoders. Both single-segment identities translate
        # the same running-time adjustment into continuous output timestamps.
        now = self.pipeline.get_current_running_time()
        if now == Gst.CLOCK_TIME_NONE:
            return False
        if paused:
            self.paused = True
            self.paused_at = now
            for name in ("video_time", "audio_time", "track_time0", "track_time1"):
                timeline = self.pipeline.get_by_name(name)
                if timeline:
                    pad = timeline.get_static_pad("sink").get_peer()
                    if pad not in self.gates:
                        self.gates[pad] = pad.add_probe(Gst.PadProbeType.BUFFER, self._gate)
        else:
            self.resume_time = now
            self.removed_time += now - self.paused_at
            for pad in self.gates:
                pad.set_offset(-self.removed_time)
            self.paused = False
        return True

    def stop(self):
        if self.pipeline is None or self.stopping:
            return
        if not self.playing:
            self.finish("Recording stopped before the first frame.")
            return
        self.stopping = True
        # Older pipewiresrc can swallow EOS sent to the whole pipeline.
        # A serialized event can block on another stream at the muxer. Let
        # each source drain independently and keep the GTK timeout running.
        for name in self.sources:
            pad = self.pipeline.get_by_name(name).get_static_pad("src")
            Thread(target=pad.push_event, args=(Gst.Event.new_eos(),),
                   name=f"vsar-eos-{name}", daemon=True).start()

    def finish(self, error=None):
        if self.pipeline is None:
            return
        self.bus.disconnect(self.listener)
        self.bus.remove_signal_watch()
        self.pipeline.set_state(Gst.State.NULL)
        for pad, probe in self.gates.items():
            pad.remove_probe(probe)
        self.gates.clear()
        self.pipeline = None
        if self.rate_lock:
            self.restore_failed = not self.rate_lock.restore()
        if self.writer:
            self.writer.finish(self._publish, error)
        else:
            self._publish(error)

    def progress(self):
        if self.output.seconds and self.writer:
            self.output.advance_ffmpeg()
        return self.output.progress()

    def _publish(self, error):
        try:
            path, error = self.output.finish(error if self.playing else error or "Incomplete recording.")
        except OSError as exc:
            path, error = None, str(exc)
        self.finished(path, error)
