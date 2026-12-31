"""Run only via integration.sh on a private D-Bus and PipeWire daemon."""
from array import array
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import socket
from statistics import median
import subprocess
import time
import unittest
from unittest.mock import patch

from gi.repository import Gio, GLib

from vsar import portal, preferences, tray, updates, webcam
from vsar.media import Gst
from vsar.window import Gtk, Window, load_styles

SESSION = portal.ROOT + "/session/test/vsar"
XML = f"""
<node>
  <interface name="{portal.Shortcuts.interface}">
    <method name="CreateSession">
      <arg type="a{{sv}}"/><arg type="o" direction="out"/>
    </method>
    <method name="BindShortcuts">
      <arg type="o"/><arg type="a(sa{{sv}})"/><arg type="s"/>
      <arg type="a{{sv}}"/><arg type="o" direction="out"/>
    </method>
  </interface>
  <interface name="{portal.SCREENSHOT}">
    <property name="version" type="u" access="read"/>
    <method name="Screenshot">
      <arg type="s"/><arg type="a{{sv}}"/><arg type="o" direction="out"/>
    </method>
  </interface>
  <interface name="{portal.CAST}">
    <property name="AvailableSourceTypes" type="u" access="read"/>
    <property name="AvailableCursorModes" type="u" access="read"/>
    <property name="version" type="u" access="read"/>
    <method name="CreateSession">
      <arg type="a{{sv}}"/><arg type="o" direction="out"/>
    </method>
    <method name="SelectSources">
      <arg type="o"/><arg type="a{{sv}}"/><arg type="o" direction="out"/>
    </method>
    <method name="Start">
      <arg type="o"/><arg type="s"/><arg type="a{{sv}}"/><arg type="o" direction="out"/>
    </method>
    <method name="OpenPipeWireRemote">
      <arg type="o"/><arg type="a{{sv}}"/><arg type="h" direction="out"/>
    </method>
  </interface>
</node>"""


class PortalStub:
    def __init__(self):
        if "VSAR_TEST_NODE" in os.environ:
            self.node = int(os.environ["VSAR_TEST_NODE"])
        else:
            nodes = json.loads(subprocess.check_output(["pw-dump"]))
            self.node = next(n["id"] for n in nodes
                             if n.get("info", {}).get("props", {}).get("node.name") == "vsartest")
        self.cancel = False
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.owner = Gio.bus_own_name_on_connection(
            self.bus, portal.DEST, Gio.BusNameOwnerFlags.NONE, None, None)
        desc = Gio.DBusNodeInfo.new_for_xml(XML)
        self.photo = Path("docs/vsar.png").resolve()
        self.source_type = None
        for interface in desc.interfaces:
            self.bus.register_object(portal.ROOT, interface, self.handle, self.property)

    def property(self, bus, sender, path, interface, key):
        return GLib.Variant("u", 3 if key == "AvailableSourceTypes" else 2)

    def handle(self, bus, sender, path, interface, method, params, invocation):
        if method == "OpenPipeWireRemote":
            with socket.socket(socket.AF_UNIX) as sock:
                sock.connect(os.path.join(os.environ["PIPEWIRE_RUNTIME_DIR"], "pipewire-0"))
                fds = Gio.UnixFDList.new()
                index = fds.append(sock.fileno())
                invocation.return_value_with_unix_fd_list(GLib.Variant("(h)", (index,)), fds)
            return
        token = params.unpack()[-1]["handle_token"]
        request = f"{portal.ROOT}/request/{sender[1:].replace('.', '_')}/{token}"
        invocation.return_value(GLib.Variant("(o)", (request,)))
        result = {}
        if method == "CreateSession":
            result["session_handle"] = GLib.Variant("s", SESSION)
        if method == "BindShortcuts":
            shortcuts = [(key, {"trigger_description": GLib.Variant("s", props["preferred_trigger"])})
                         for key, props in params.unpack()[1]]
            result["shortcuts"] = GLib.Variant("a(sa{sv})", shortcuts)
        if method == "SelectSources":
            self.source_type = params.unpack()[-1]["types"]
        if method == "Screenshot":
            self.interactive = params.unpack()[-1]["interactive"]
            result["uri"] = GLib.Variant("s", self.photo.as_uri())
        if method == "Start":
            result["streams"] = GLib.Variant("a(ua{sv})", [(self.node, {})])
        status = 1 if self.cancel and method in ("Start", "Screenshot") else 0
        bus.emit_signal(sender, request, portal.REQUEST, "Response",
                        GLib.Variant("(ua{sv})", (status, result)))


class TrayHost:
    """Expose a watcher's registration endpoint on the isolated session bus."""
    xml = f"""
    <node><interface name="{tray.WATCHER}">
      <method name="RegisterStatusNotifierItem"><arg type="s"/></method>
      <property name="IsStatusNotifierHostRegistered" type="b" access="read"/>
    </interface></node>"""

    def __init__(self, bus):
        self.bus = bus
        info = Gio.DBusNodeInfo.new_for_xml(self.xml).interfaces[0]
        self.registration = bus.register_object(
            tray.WATCH_PATH, info, self.register, lambda *_: GLib.Variant("b", True))
        self.start()

    def start(self):
        self.owner = Gio.bus_own_name_on_connection(
            self.bus, tray.WATCHER, Gio.BusNameOwnerFlags.NONE, None, None)

    def register(self, bus, sender, path, interface, method, params, invocation):
        self.sender = sender
        self.path, = params.unpack()
        invocation.return_value(None)


class Integration(unittest.TestCase):
    def tray_call(self, host, path, interface, method, args):
        results = []
        host.bus.call(host.sender, path, interface, method, args, None,
                      Gio.DBusCallFlags.NONE, 1500, None,
                      lambda bus, result: results.append(result))
        self.wait_for(lambda: results)
        return host.bus.call_finish(results[0]).unpack()

    def tray_properties(self, host):
        return self.tray_call(host, host.path, tray.PROPERTIES, "GetAll",
                              GLib.Variant("(s)", (tray.ITEM,)))[0]

    def click_tray(self, host, label):
        _, layout = self.tray_call(host, tray.MENU, "com.canonical.dbusmenu", "GetLayout",
                                   GLib.Variant("(iias)", (0, -1, [])))
        item = next(i for i, props, _ in layout[2] if props.get("label") == label)
        self.tray_call(host, tray.MENU, "com.canonical.dbusmenu", "Event",
                       GLib.Variant("(isvu)", (item, "clicked", GLib.Variant("i", 0), 0)))

    def wait_for(self, condition, seconds=5):
        deadline = time.monotonic() + seconds
        context = GLib.MainContext.default()
        while not condition():
            context.iteration(False)
            time.sleep(0.002)
            if time.monotonic() > deadline:
                self.fail(f"{self.win.state}: {self.win.info.get_text()}")

    def check_camera(self, win):
        # Replace the V4L2 source itself. Never open a camera in this test.
        feed = webcam.source().replace("v4l2src name=camera do-timestamp=true",
            "videotestsrc name=camera pattern=red is-live=true ! "
            "video/x-raw,width=320,height=180,framerate=30/1")
        with patch.object(webcam, "devices", return_value={"/dev/test": "Test camera"}), \
                patch.object(webcam, "source", return_value=feed), \
                patch.object(webcam, "select_device") as selected:
            win.panel.refresh()
            win.panel.layout.x, win.panel.layout.y = 0.96, 0.94
            win.panel.controls.get_first_child().get_next_sibling().set_value(25)
            win.video.set_selected(win.modes.index("Webcam"))
            self.assertFalse(win.cam_switch.get_visible())
            caps = {30: {(320, 180): {"MJPG"}, (640, 480): {"YUYV"}}}
            with patch.object(webcam, "capabilities", return_value=(caps, True)):
                win.cam_button.emit("clicked")
                self.wait_for(win.panel.get_visible)
                self.assertTrue(win.panel.fixed.get_visible())
                win.panel.quality.set_selected(2)
                self.assertEqual(win.panel.resolution, (320, 180, {"MJPG"}))
                win.fps.set_selected(2)
                self.assertIsNone(win.panel.resolution)
                win.fps.set_selected(1)
                win.panel.quality.set_selected(2)
                win.panel.close()
            win.action.emit("clicked")
            self.wait_for(lambda: win.state == "recording")
            self.assertIsNone(win.portal)
            self.assertFalse(win.panel.quality.get_sensitive())
            selected.assert_called_once_with(win.recording.pipeline, "/dev/test")
            self.wait_for(lambda: win.clock.get_text() >= "00:00:01")
            win.action.emit("clicked")
            self.wait_for(lambda: win.state == "idle")
            self.assertTrue(self.red_pixel(win.last, 0.4, 150, 100))

            win.video.set_selected(0)
            win.cam_switch.set_active(True)
            win.action.emit("clicked")
            self.wait_for(lambda: win.state == "recording")
            win.cam_button.emit("clicked")
            panel = win.panel
            self.wait_for(lambda: panel.canvas.get_width() > 0)
            self.wait_for(lambda: win.clock.get_text() >= "00:00:01")
            self.assertEqual(panel.layout.frame, (640, 360))
            self.assertEqual(panel.layout.camera, (320, 180))
            left, top, w, h = panel._rectangle(panel.canvas.get_width(), panel.canvas.get_height())
            x, y, cw, ch = panel.layout.rect(w, h)
            panel._begin(None, left + x + cw/2, top + y + ch/2)
            panel._drag(None, -w, -h)
            self.assertEqual((panel.layout.x, panel.layout.y), (0, 0))
            panel.controls.get_first_child().get_next_sibling().set_value(38)
            panel.close()
            self.wait_for(lambda: win.clock.get_text() >= "00:00:02")
            win.action.emit("clicked")
            self.wait_for(lambda: win.state == "idle")
            self.assertTrue(self.red_pixel(win.last, 0.6, 540, 300))
            self.assertFalse(self.red_pixel(win.last, 0.6, 80, 60))
            self.assertTrue(self.red_pixel(win.last, 1.7, 210, 80))
            self.assertFalse(self.red_pixel(win.last, 1.7, 540, 300))
            win.cam_switch.set_active(False)

    def red_pixel(self, path, timestamp, x, y):
        rgb = subprocess.check_output([
            "ffmpeg", "-v", "error", "-ss", str(timestamp), "-i", path, "-an",
            "-frames:v", "1", "-vf", f"crop=2:2:{x}:{y}", "-pix_fmt", "rgb24",
            "-f", "rawvideo", "-"])
        self.assertEqual(len(rgb), 12)
        return rgb[0] > 170 and rgb[1] < 80 and rgb[2] < 80

    def check_audio_only(self, win, host):
        win.cam_switch.set_active(True)
        win.video.set_selected(win.modes.index("None"))
        self.assertFalse(win.uses_camera)
        self.assertFalse(win.fps.get_visible())
        for menu in (win.output, win.mic):
            menu.popup()
            self.wait_for(lambda: menu.menu.get_child() is not None)
            off = menu.menu.get_child().get_child().get_child().get_first_child()
            off.emit("clicked")
            self.assertEqual(menu.caption.get_text(), "None")
        self.assertFalse(win.action.get_sensitive())
        self.assertFalse(win.tray.toggle.property_get_bool("enabled"))
        self.assertTrue(win.photo.get_sensitive())
        previous = set(win.folder.iterdir())
        win.action.emit("clicked")
        self.click_tray(host, "Start recording")
        self.assertEqual(win.state, "idle")
        self.assertIsNone(win.portal)
        self.assertIsNone(win.recording)
        self.assertEqual(set(win.folder.iterdir()), previous)
        self.assertEqual(len(win.profiles), 2)
        with patch("vsar.window.ScreenCast", side_effect=AssertionError("desktop requested")), \
                patch("vsar.webcam.source", side_effect=AssertionError("camera requested")):
            for i, codec in enumerate(("opus", "flac")):
                win.system.set_active(i == 0)
                win.microphone.set_active(i == 1)
                win.format.set_selected(i)
                self.assertTrue(win.action.get_sensitive())
                win.action.emit("clicked")
                self.wait_for(lambda: win.state == "recording")
                self.assertIsNone(win.portal)
                self.assertEqual(win.recording.sources, ["audio0"])
                self.assertEqual(win.active_bars, [win.bars[i]])
                self.wait_for(lambda: win.active_bars[0].get_tooltip_text())
                win.pause.emit("clicked")
                self.assertEqual(win.state, "paused")
                self.click_tray(host, "Resume")
                self.wait_for(lambda: win.state == "recording")
                self.wait_for(lambda: win.clock.get_text() >= "00:00:01")
                win.action.emit("clicked")
                self.wait_for(lambda: win.state == "idle")
                streams = json.loads(subprocess.check_output([
                    "ffprobe", "-v", "error", "-of", "json", "-show_streams", win.last]))["streams"]
                self.assertEqual([(s["codec_type"], s["codec_name"]) for s in streams],
                                 [("audio", codec)])
        win.video.set_selected(0)
        win.system.set_active(True)

    def check_separate_tracks(self, win):
        # Distinguishable signals on two private virtual devices also detect
        # duplicated or swapped tracks. Never route a test tone to the desktop.
        server = f"unix:{Path.home()}/pulse/native"
        self.assertEqual(os.environ["PULSE_SERVER"], server)
        signals = (("vsar_dummy", 360), ("second_sink", 910))
        audio = Gst.parse_launch(" ".join(
            f"audiotestsrc is-live=true freq={freq} volume=0.25 ! "
            f"audio/x-raw,rate=48000,channels=2 ! pulsesink name=out{i} device={device}"
            for i, (device, freq) in enumerate(signals)))
        for i in range(len(signals)):
            audio.get_by_name(f"out{i}").set_property("server", server)
        previous, mic = win.last, win.mic.selected
        try:
            win.mic.selected = "second_mic"
            self.assertNotEqual(audio.set_state(Gst.State.PLAYING), Gst.StateChangeReturn.FAILURE)
            win.action.emit("clicked")
            self.wait_for(lambda: win.state == "recording")
            self.assertEqual(win.devices, ["vsar_dummy.monitor", "second_mic"])
            self.wait_for(lambda: win.clock.get_text() >= "00:00:01")
            for _ in range(3):
                win.pause.emit("clicked")
                self.assertEqual(win.state, "paused")
                until = time.monotonic() + 0.13
                self.wait_for(lambda: time.monotonic() >= until)
                win.pause.emit("clicked")
                self.assertEqual(win.state, "recording")
                until = time.monotonic() + 0.19
                self.wait_for(lambda: time.monotonic() >= until)
            self.wait_for(lambda: win.clock.get_text() >= "00:00:02")
            elapsed = time.monotonic() - win.begin
            win.action.emit("clicked")
            self.wait_for(lambda: win.state == "idle")
        finally:
            audio.set_state(Gst.State.NULL)
            win.mic.selected = mic
        self.assertNotEqual(win.last, previous, win.info.get_text())
        data = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-of", "json", "-show_entries",
            "stream=codec_type,index:format=duration:packet=stream_index,pts_time", win.last]))
        self.assertCountEqual([s["codec_type"] for s in data["streams"]], ["video", "audio", "audio"])
        self.assertAlmostEqual(float(data["format"]["duration"]), elapsed, delta=0.25)
        decode = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", win.last]
        subprocess.run(decode + ["-map", "0:v", "-f", "null", "-"], check=True)
        tracks = [s["index"] for s in data["streams"] if s["codec_type"] == "audio"]
        for index, (_, expected) in zip(tracks, signals):
            pts = [float(p["pts_time"]) for p in data["packets"] if p["stream_index"] == index]
            # Each Opus packet spans 20 ms. Allow for timestamp rounding.
            for start, end in zip(pts, pts[1:]):
                self.assertAlmostEqual(end - start, 0.020, delta=0.002)
            raw = subprocess.check_output(decode + ["-map", f"0:{index}", "-ac", "1",
                                                    "-ar", "48000", "-f", "s16le", "-"])
            samples = array("h", raw)
            self.assertAlmostEqual(len(samples) / 48000, elapsed, delta=0.25)
            # Estimate the frequency from positive zero crossings in 100 ms windows.
            blocks = (samples[i:i+4800] for i in range(4800, len(samples)-4800, 4800))
            rates = [10 * sum(x < 0 <= y for x, y in zip(block, block[1:])) for block in blocks]
            self.assertAlmostEqual(median(rates), expected, delta=50)

    def check_menus(self, win, desktop_theme):
        # A lost theme leaves dropdowns and their menu rows as bare text.
        height = Gtk.Orientation.VERTICAL
        text = Gtk.Label(label=win.profiles[0].title).measure(height, -1).natural
        for theme in (1, 0, 2, 1, 0, 1):
            win.studio.theme.set_selected(theme)
            if theme == 0:
                self.assertEqual(Gtk.Settings.get_default().props.gtk_theme_name, desktop_theme)
            for widget in (win.format, win.output, win.mic, win.studio.quality, win.panel.selector):
                self.assertGreater(widget.measure(height, -1).natural, text, widget.get_css_name())
            toggle = next(w for w in win.format if isinstance(w, Gtk.ToggleButton))
            menu = next(w for w in win.format if isinstance(w, Gtk.Popover))
            toggle.set_active(True)
            self.wait_for(lambda: menu.get_mapped() and menu.get_height() > 0)
            self.assertGreater(menu.get_height(), text * len(win.profiles))
            menu.popdown()
            self.wait_for(lambda: not menu.get_mapped())

    def check_studio(self, win, host):
        studio = win.studio
        win.system.set_active(True)
        win.microphone.set_active(True)
        studio.bind_keys()
        self.wait_for(lambda: "CTRL+SHIFT+m" in studio.key_text.get_text())
        host.bus.emit_signal(None, portal.ROOT, portal.Shortcuts.interface, "Activated",
                             GLib.Variant("(osta{sv})", (SESSION, "mute", 1, {})))
        self.wait_for(lambda: studio.mutes[1].get_active())
        win.toggle_mic()
        studio.disconnect_keys()
        newer = updates.Release("v99.1.0", "deb", "vsar_99.1.0-1_all.deb")
        with patch.object(updates, "check", return_value=newer), patch.object(updates, "install") as install:
            studio.check_btn.emit("clicked")
            self.wait_for(lambda: studio.install_btn.get_visible())
            studio.install_btn.emit("clicked")
            dialog = next(d for d in Gtk.Window.list_toplevels() if isinstance(d, Gtk.MessageDialog))
            dialog.response(Gtk.ResponseType.CANCEL)
            install.assert_not_called()
        studio.quality.set_selected(4)
        studio.rate.set_value(2500)
        self.assertEqual(studio.bitrate, 2500000)
        studio.separate.set_active(True)
        self.check_separate_tracks(win)

        studio.drawing.set_active(True)
        studio.pointer.set_active(True)
        studio.set_logo(str(Path("docs/vsar.png").resolve()))
        studio.replay.set_selected(1)
        studio.duration.set_value(1)
        win.schedule(datetime.now() + timedelta(seconds=1))
        self.assertEqual(win.state, "scheduled")
        self.wait_for(lambda: win.state == "recording", seconds=8)
        self.assertFalse(studio.install_btn.get_sensitive())
        out = win.recording.output
        pipe = win.recording.pipeline
        studio.volumes[0].set_value(75)
        self.assertAlmostEqual(pipe.get_by_name("gain0").get_property("volume"), .75)
        self.click_tray(host, "Mute microphone")
        self.wait_for(lambda: pipe.get_by_name("gain1").get_property("mute"))
        win.toggle_mic()
        self.assertFalse(pipe.get_by_name("gain1").get_property("mute"))
        self.wait_for(lambda: win.board and win.board.rect[2] > 1)
        win.board.pen.set_selected(1)
        win.board.press(None, 1, 150, 100)
        win.board.move(None, 400, 250)
        win.board.release()
        self.assertEqual(len(win.overlay.lines[0][1]), 2)
        self.wait_for(lambda: out.count >= 1, seconds=9)
        win.export_replay()
        self.wait_for(lambda: not win.exporting)
        self.assertIn("Replay saved", win.photo_info.get_text())
        win.begin -= 61
        self.wait_for(lambda: win.state == "idle", seconds=10)
        self.assertFalse(out.folder.exists())
        clips = list(win.folder.glob("VSAR-Replay-*.webm"))
        self.assertEqual(len(clips), 2)
        for clip in clips:
            streams = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                "stream=codec_type", "-of", "csv=p=0", clip], text=True).splitlines()
            self.assertCountEqual(streams, ["video", "audio", "audio"])
            subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", clip,
                            "-map", "0", "-f", "null", "-"], check=True)
        studio.book.set_current_page(4)
        studio.present()
        self.wait_for(lambda: studio.items.get_first_child())
        studio.close()
        studio.book.set_current_page(0)
        studio.set_logo("")
        studio.drawing.set_active(False)
        studio.pointer.set_active(False)
        studio.separate.set_active(False)
        studio.replay.set_selected(0)
        studio.duration.set_value(0)

    def test_capture(self):
        self.assertEqual(os.environ["PIPEWIRE_RUNTIME_DIR"], os.environ["HOME"])
        stub = PortalStub()
        app = Gtk.Application(application_id="io.github.gabriel_moisa.vsar.Test")
        app.register()
        load_styles()
        desktop_theme = Gtk.Settings.get_default().props.gtk_theme_name
        self.win = win = Window(app, {"AvailableSourceTypes": 3, "AvailableCursorModes": 2})
        win.folder = Path.home() / "Clips"
        win.folder.mkdir()
        win._show_folder()
        preferences.write({"folder": str(win.folder / "unmounted"), "camera": "/missing",
                           "fps": 48, "video": "Webcam", "video_format": "MP4 · H.264 · Missing"})
        win._restore_preferences()
        self.assertEqual(win.folder, Path.home() / "Clips")
        self.assertTrue(win.audio_only)
        self.assertEqual(win.frame_rate, 30)
        win.video.set_selected(0)
        self.assertEqual(win.profiles[win.format.get_selected()].encoder, "libx264")
        win.format.set_selected(0)
        win.present()
        self.wait_for(lambda: win.format.get_width() > 0)
        self.check_menus(win, desktop_theme)
        self.assertFalse(win.tray.available)
        host = TrayHost(stub.bus)
        self.wait_for(lambda: win.tray.available)
        idle = self.tray_properties(host)
        self.assertEqual(idle["Title"], "VSAR · Idle")
        win.close()
        self.assertFalse(win.get_visible())
        Gio.bus_unown_name(host.owner)
        self.wait_for(lambda: win.get_visible() and not win.tray.available)
        host.start()
        self.wait_for(lambda: win.tray.available)
        win.close()
        self.click_tray(host, "Show VSAR")
        self.wait_for(win.get_visible)
        win.check_button.emit("clicked")
        report = next(w for w in Gtk.Window.list_toplevels() if w.get_transient_for() == win and w.get_visible())
        body = report.get_child().get_child().get_child()
        self.wait_for(lambda: "Video portal" in body.get_text())
        self.assertIn("✓  Video portal", body.get_text())
        self.assertIn("✓  MP4 · H.264 + AAC", body.get_text())
        self.assertIn(str(win.folder), body.get_text())
        report.destroy()
        if not hasattr(Gtk, "FileDialog"):
            win.destination.emit("clicked")
            self.assertTrue(win.chooser.get_visible())
            win.chooser.emit("response", Gtk.ResponseType.CANCEL)
            self.assertIsNone(win.chooser)
        stub.cancel = True
        win.photo.emit("clicked")
        self.wait_for(lambda: win.shot is None)
        self.assertTrue(stub.interactive)
        self.assertFalse(list(win.folder.iterdir()))
        win.action.emit("clicked")
        self.wait_for(lambda: win.state == "idle")
        self.assertFalse(list(win.folder.iterdir()))
        self.assertIsNone(win.portal)
        stub.cancel = False
        win.action.emit("clicked")
        self.wait_for(lambda: win.state == "countdown")
        self.assertEqual(self.tray_properties(host)["XAyatanaLabel"], "")
        win.action.emit("clicked")
        self.assertEqual(win.state, "idle")
        self.assertIsNone(win.timer)
        self.assertFalse(list(win.folder.iterdir()))
        win.delay.set_selected(0)
        win.microphone.set_active(True)
        win.action.emit("clicked")
        self.wait_for(lambda: win.state == "recording")
        self.wait_for(lambda: win.clock.get_text() == "00:00:01")
        active = self.tray_properties(host)
        self.assertEqual(active["XAyatanaLabel"], "REC")
        self.assertNotEqual(active["IconPixmap"], idle["IconPixmap"])
        self.assertEqual(win.devices, ["vsar_dummy.monitor", "vsar_mic"])
        self.assertEqual(stub.source_type, 1)
        self.assertTrue(win.meters.get_visible())
        self.wait_for(lambda: all(b.get_tooltip_text() for b in win.bars))
        self.click_tray(host, "Pause")
        self.wait_for(lambda: win.state == "paused")
        self.assertEqual(self.tray_properties(host)["Title"], "VSAR · Paused")
        frozen = win.clock.get_text()
        until = time.monotonic() + 1.3
        self.wait_for(lambda: time.monotonic() >= until)
        self.assertEqual(win.clock.get_text(), frozen)
        self.assertTrue(all(b.get_fraction() == 0 for b in win.bars))
        win.pause.emit("clicked")
        self.wait_for(lambda: win.clock.get_text() >= "00:00:02")
        win.photo.emit("clicked")
        self.wait_for(lambda: win.shot is None)
        self.assertEqual(win.state, "recording")
        self.assertIsNotNone(win.last_png, win.photo_info.get_text())
        self.assertEqual(win.last_png.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertTrue(stub.photo.is_file())
        self.assertEqual(win.last_png.parent, win.folder)
        win.close()
        self.assertFalse(win.get_visible())
        self.assertEqual(win.state, "recording")
        self.click_tray(host, "Pause")
        self.wait_for(lambda: win.state == "paused")
        elapsed = win.paused_at - win.begin
        self.click_tray(host, "Stop and save")
        self.wait_for(lambda: win.state == "idle")
        self.assertEqual(self.tray_properties(host)["Title"], "VSAR · Idle")
        self.assertIsNotNone(win.last, win.info.get_text())
        data = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-of", "json", "-show_streams", "-show_format", win.last]))
        self.assertEqual({s["codec_name"] for s in data["streams"]}, {"vp9", "opus"})
        self.assertAlmostEqual(float(data["format"]["duration"]), elapsed, delta=0.45)
        packets = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_packets", "-show_entries",
            "packet=codec_type,pts_time", "-of", "json", win.last]))["packets"]
        ends = []
        for kind in ("audio", "video"):
            times = [float(p["pts_time"]) for p in packets if p["codec_type"] == kind]
            self.assertLess(max(b-a for a, b in zip(times, times[1:])), 0.15)
            ends.append(times[-1])
        self.assertAlmostEqual(*ends, delta=0.2)
        self.assertEqual(list(win.folder.glob("*.webm")), [win.last])
        audio = next(s for s in data["streams"] if s["codec_type"] == "audio")
        self.assertEqual(audio["channels"], 2)
        first = win.last
        win.microphone.set_active(False)
        win.system.set_active(False)
        win.video.set_selected(1)
        win.format.set_selected(1)
        win.fps.set_selected(0)
        win.action.emit("clicked")
        self.wait_for(lambda: win.state == "recording")
        self.assertEqual(stub.source_type, 2)
        with patch("vsar.media.RESERVE", 10**18):
            self.wait_for(lambda: win.state == "idle")
            self.assertIn("Stopped automatically", win.info.get_text())
            self.assertNotEqual(win.last, first)
            data = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-of", "json", "-show_streams", win.last]))
            self.assertEqual(len(data["streams"]), 1)
            self.assertEqual(data["streams"][0]["r_frame_rate"], "15/1")
            win.action.emit("clicked")
            self.assertIn("Low disk space", win.info.get_text())
        self.assertEqual(len(list(win.folder.glob("*.webm"))), 2)
        win.microphone.set_active(True)
        win.fps.set_selected(2)
        win.action.emit("clicked")
        self.wait_for(lambda: win.state == "recording")
        self.assertEqual(win.devices, ["vsar_mic"])
        self.wait_for(lambda: win.clock.get_text() == "00:00:01")
        stub.bus.emit_signal(None, SESSION, portal.SESSION, "Closed",
                             GLib.Variant("(a{sv})", ({},)))
        self.wait_for(lambda: win.state == "idle")
        self.assertEqual(len(list(win.folder.glob("*.webm"))), 3)
        data = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-of", "json", "-show_streams", win.last]))
        self.assertEqual(data["streams"][0]["r_frame_rate"], "60/1")
        self.assertEqual(len(data["streams"]), 2)
        self.assertIsNone(win.portal)
        previous_png = win.last_png
        win.activate_action("win.screenshot", None)
        self.wait_for(lambda: win.shot is None)
        self.assertNotEqual(win.last_png, previous_png)
        self.assertTrue(previous_png.exists())

        win.video.set_selected(2)
        win.action.emit("clicked")
        self.wait_for(lambda: win.picker is not None)
        win.picker.close()
        self.wait_for(lambda: win.state == "idle")
        self.assertIsNone(win.picker)
        self.assertIsNone(win.preview)
        self.assertIsNone(win.portal)
        self.assertEqual(win.profiles[2].encoder, "libx264")
        win.format.set_selected(2)
        win.fps.set_selected(1)
        for menu, key in [(win.output, "second_sink"), (win.mic, "second_mic")]:
            menu.grab_focus()
            menu.popup()
            self.wait_for(lambda: menu.menu.get_child() is not None)
            button = menu.menu.get_child().get_child().get_child().get_first_child()
            while button and key not in button.get_tooltip_text():
                button = button.get_next_sibling()
            self.assertIsNotNone(button)
            button.emit("clicked")
            self.assertEqual(menu.selected, key)
        win._save_preferences()
        win.format.set_selected(0)
        win.fps.set_selected(2)
        win.folder = Path.home()
        win.mic.selected = win.output.selected = None
        win._restore_preferences()
        self.assertEqual(win.folder, Path.home() / "Clips")
        self.assertEqual(win.frame_rate, 30)
        self.assertEqual(win.format.get_selected(), 2)
        self.assertEqual((win.output.selected, win.mic.selected), ("second_sink", "second_mic"))
        win.action.emit("clicked")
        self.wait_for(lambda: win.picker is not None)
        self.assertEqual(stub.source_type, 1)
        picker = win.picker
        self.wait_for(lambda: picker.canvas.get_width() > 0)
        scale, x, y = picker.transform()
        picker._begin(None, x+400*scale, y+240*scale)
        picker._update(None, -320*scale, -180*scale)
        self.assertEqual(picker.rect, (80, 60, 320, 180))
        picker.accept.emit("clicked")
        self.wait_for(lambda: win.state == "recording")
        self.assertEqual(win.devices, ["second_sink.monitor", "second_mic"])
        for _ in range(2):
            win.pause.emit("clicked")
            until = time.monotonic() + 0.4
            self.wait_for(lambda: time.monotonic() >= until)
            win.pause.emit("clicked")
            until = time.monotonic() + 0.2
            self.wait_for(lambda: time.monotonic() >= until)
        self.wait_for(lambda: win.clock.get_text() == "00:00:01")
        win.action.emit("clicked")
        self.wait_for(lambda: win.state == "idle")
        self.assertEqual(win.last.suffix, ".mp4", win.info.get_text())
        data = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-of", "json", "-show_streams", win.last]))
        video = next(s for s in data["streams"] if s["codec_type"] == "video")
        self.assertEqual((video["width"], video["height"]), (320, 180))
        self.assertEqual({s["codec_name"] for s in data["streams"]}, {"h264", "aac"})
        self.assertEqual(video["pix_fmt"], "yuv420p")
        self.assertAlmostEqual(float(video["duration"]), float(next(
            s["duration"] for s in data["streams"] if s["codec_type"] == "audio")), delta=0.25)
        win.format.set_selected(3)
        win.video.set_selected(0)
        win.action.emit("clicked")
        self.wait_for(lambda: win.state == "recording")
        self.wait_for(lambda: win.clock.get_text() == "00:00:01")
        win.action.emit("clicked")
        self.wait_for(lambda: win.state == "idle")
        self.assertEqual(win.last.suffix, ".mkv")
        win.microphone.set_active(False)
        win.system.set_active(False)
        for i, profile in enumerate(win.profiles):
            if profile.extension != "mp4":
                continue
            win.format.set_selected(i)
            win.action.emit("clicked")
            self.wait_for(lambda: win.state == "recording")
            self.wait_for(lambda: win.clock.get_text() == "00:00:01")
            win.action.emit("clicked")
            self.wait_for(lambda: win.state == "idle")
            self.assertEqual(win.last.suffix, ".mp4", win.info.get_text())
            data = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-of", "json", "-show_streams", win.last]))
            self.assertEqual(len(data["streams"]), 1)
            codec = "h264" if profile.ffmpeg else "vp9"
            self.assertEqual(data["streams"][0]["codec_name"], codec)
        win.system.set_active(True)
        for path in win.folder.iterdir():
            self.assertNotEqual(path.suffix, ".part")
            subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", path,
                            "-f", "null", "-"], check=True)
        # Accelerate the five-minute preset to one second on the isolated source.
        win.split.set_selected(1)
        win.microphone.set_active(True)
        with patch("vsar.window.SEGMENTS", (0, 1, 900, 1800, 3600)):
            for idx in (0, 2):
                win.format.set_selected(idx)
                win.action.emit("clicked")
                self.wait_for(lambda: win.state == "recording")
                output = win.recording.output
                self.wait_for(lambda: output.count > 0, seconds=8)
                self.assertEqual(win.state, "recording")
                first = output.path(1).with_suffix("")
                subprocess.run(["ffprobe", "-v", "error", first], check=True)
                self.wait_for(lambda: win.clock.get_text() >= "00:00:03")
                win.action.emit("clicked")
                self.wait_for(lambda: win.state == "idle")
                self.assertEqual(win.last, output.folder)
                self.assertGreaterEqual(output.count, 2)
                self.assertFalse(list(win.last.glob("*.part")))
                for part in win.last.iterdir():
                    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", part,
                                    "-f", "null", "-"], check=True)
        win.output.selected = "unplugged_sink"
        win.action.emit("clicked")
        self.wait_for(lambda: win.state == "idle")
        self.assertIn("Choose another device", win.info.get_text())
        win.output.selected = None
        win.split.set_selected(0)
        win.format.set_selected(0)
        self.check_audio_only(win, host)
        self.check_camera(win)
        win.format.set_selected(2)
        with patch.object(webcam, "source", return_value=webcam.source().replace(
                "! capsfilter", "! jpegenc ! capsfilter")):
            self.check_camera(win)
        win.format.set_selected(0)
        self.check_studio(win, host)
        self.click_tray(host, "Start recording")
        self.wait_for(lambda: win.state == "recording")
        self.wait_for(lambda: win.clock.get_text() == "00:00:01")
        win.close()
        self.assertFalse(win.get_visible())
        self.click_tray(host, "Quit VSAR")
        self.wait_for(lambda: not app.get_windows())
        self.assertTrue(win.last.is_file())
        subprocess.run(["ffprobe", "-v", "error", win.last], check=True)


if __name__ == "__main__":
    unittest.main()
