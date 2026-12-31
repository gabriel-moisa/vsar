"""Non-capturing checks for degraded installations."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from vsar import compat, media, mp4, packages, preferences


class Compatibility(unittest.TestCase):
    def test_preferences(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "settings" / "preferences.json"
            with patch.object(preferences, "location", return_value=path):
                self.assertEqual(preferences.read(), {})
                data = {"video": "Window", "folder": "/tmp/Capturi noi", "fps": 60}
                preferences.write(data)
                self.assertEqual(preferences.read(), data)
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                for bad in ("{}", "[]", "{", '{"fps": true, "mic": []}', "null"):
                    path.write_text(bad)
                    self.assertEqual(preferences.read(), {})
                with patch("vsar.preferences.os.replace", side_effect=OSError):
                    with self.assertRaises(OSError):
                        preferences.write(data)
                self.assertEqual(list(path.parent.iterdir()), [path])

    def test_probe_hardware(self):
        # A listed encoder is insufficient. A second GPU may work when the first fails.
        with patch.object(mp4, "_encoders", return_value={"h264_vaapi", "aac"}), \
                patch("vsar.mp4.subprocess.run", side_effect=[OSError(), Mock()]) as run:
            self.assertEqual(mp4._probe("test-ffmpeg", "h264_vaapi", ("gpu0", "gpu1")),
                             ("-vaapi_device", "gpu1"))
            self.assertEqual(run.call_count, 2)
            self.assertIsNone(mp4._probe("test-ffmpeg", "h264_nvenc", ()))
        mp4._probe.cache_clear()

    def test_package_hints(self):
        for distro, arch in (({"ID": "cachyos"}, True), ({"ID_LIKE": "arch linux"}, True),
                             ({"ID": "ubuntu", "ID_LIKE": "debian"}, False)):
            with patch("platform.freedesktop_os_release", return_value=distro):
                self.assertEqual(packages.is_arch(), arch)
            with patch.object(packages, "ARCH", arch), patch.dict(os.environ, PATH=""):
                self.assertIn("libpulse" if arch else "pulseaudio-utils", compat.audio_issue())
                self.assertIn("pipewire " if arch else "pipewire-bin ", compat.pipewire_status()[1])
        with patch.dict(os.environ, XDG_CURRENT_DESKTOP="KDE"):
            self.assertIn("xdg-desktop-portal-kde", packages.portal_hint())

    def test_flatpak_pipewire_uses_the_portal(self):
        with patch("vsar.compat.os.path.exists", side_effect=lambda path: path == "/.flatpak-info"), \
                patch("vsar.compat.subprocess.run") as run:
            state, message = compat.pipewire_status()
            self.assertEqual(state, "info")
            self.assertIn("portal", message)
            run.assert_not_called()

    def test_missing_python_modules(self):
        with patch("vsar.compat.dependencies", return_value=["python3-gi"]):
            self.assertEqual(compat.report()[-1], ("stop", "Required dependencies", "python3-gi"))

    def test_unavailable_optional_features(self):
        with patch("vsar.compat.cairo_available", return_value=False):
            self.assertEqual(compat.video_modes({"AvailableSourceTypes": 3}), ["Screen", "Window"])
        self.assertEqual(compat.video_modes({"AvailableSourceTypes": 2}), ["Window"])
        self.assertEqual(compat.video_modes({"AvailableSourceTypes": 4}), [])
        with patch.dict(os.environ, PATH=""):
            self.assertIn("pactl", compat.audio_issue())
            profiles = media.available_profiles()
            self.assertNotIn("libx264", [p.encoder for p in profiles])
            self.assertTrue(any(p.extension == "webm" for p in profiles))

    def test_disk_without_writing(self):
        with tempfile.TemporaryDirectory() as path:
            destination = Path(path) / "new" / "clips"
            self.assertTrue(compat.storage_info(destination, 0)[0])
            self.assertFalse(compat.storage_info(destination, 10**18)[0])
            self.assertFalse(destination.exists())
            target = Path(path) / "file"
            target.touch()
            self.assertFalse(compat.storage_info(target, 0)[0])

    def test_missing_portal(self):
        with patch("vsar.portal.capabilities", return_value=({}, {})), \
                patch("vsar.compat.audio_issue", return_value="No audio"):
            results = compat.report(Path("/tmp"), "test")
            states = {name: status for status, name, info in results}
            self.assertEqual(states["Video portal"], "stop")
            self.assertEqual(states["Audio"], "warn")
            self.assertEqual(states["PNG"], "warn")

    def test_camera_discovery_without_opening_devices(self):
        from vsar import webcam
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            for i, caps in enumerate((":capture:", ":", ":capture:")):
                node = root / f"video{i}"
                node.mkdir()
                (node / "name").write_text("USB camera")
                (node / "dev").write_text(f"81:{i}")
                (root / f"c81:{i}").write_text("E:ID_V4L_CAPABILITIES=" + caps)
            self.assertEqual(list(webcam.devices(root, root)), ["/dev/video0", "/dev/video2"])

    def test_overlay_fits_portrait_and_landscape(self):
        from vsar.webcam import Layout
        for frame in ((1280, 720), (200, 400), (500, 48)):
            for position in (0, 0.6, 1):
                layout = Layout(position, position, 0.55, frame, (640, 480))
                x, y, w, h = layout.rect(*frame)
                self.assertGreaterEqual(min(x, y), 0)
                self.assertLessEqual(x + w, frame[0])
                self.assertLessEqual(y + h, frame[1])

    def test_legacy_screen_clock(self):
        buffer = media.Gst.Buffer.new()
        info, pad = Mock(), Mock()
        info.get_buffer.return_value = buffer
        pad.get_parent_element.return_value.get_current_running_time.return_value = 120000000
        for pts, dts in [(0, 0), (0, media.Gst.CLOCK_TIME_NONE), (50000000, 0)]:
            buffer.pts, buffer.dts = pts, dts
            self.assertEqual(media.clock_legacy_screen(pad, info), media.Gst.PadProbeReturn.OK)
            expected = (120000000, media.Gst.CLOCK_TIME_NONE) if pts == dts == 0 else (pts, dts)
            self.assertEqual((buffer.pts, buffer.dts), expected)

    def test_exact_camera_modes(self):
        from vsar import webcam
        modes = webcam.parse_modes("""
            [0]: 'MJPG'
                Size: Discrete 1920x1080
                    Interval: Discrete 0.017s (60.000 fps)
                    Interval: Discrete 0.033s (30.000 fps)
                Size: Discrete 3840x2160
                    Interval: Discrete 0.033s (30.000 fps)
            [1]: 'YUYV'
                Size: Discrete 1920x1080
                    Interval: Discrete 0.033s (30.000 fps)
            [2]: 'H264'
                Size: Discrete 1920x1080
                    Interval: Discrete 0.033s (30.000 fps)
        """)
        self.assertEqual(modes[30][1920, 1080], {"YUYV", "MJPG"})
        self.assertEqual(modes[60], {(1920, 1080): {"MJPG"}})
        caps = webcam.source(30, (3840, 2160, modes[30][3840, 2160]))
        self.assertIn("image/jpeg,width=3840,height=2160,framerate=30/1", caps)
        self.assertNotIn("1280", caps)
        with patch.dict(os.environ, PATH=""):
            self.assertEqual(webcam.capabilities("/dev/test"), ({}, False))

    def test_restore_frame_rate_only_on_same_device(self):
        from vsar import webcam
        key = "exposure_dynamic_framerate"
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "camera"
            path.touch()
            with patch.object(webcam, "_control", return_value=key + ": 1") as control:
                lock = webcam.FixedRate(path)
                lock.enable()
                control.assert_called_with(path, "-c", key + "=0")
                self.assertTrue(lock.restore())
                control.assert_called_with(path, "-c", key + "=1")
                lock.enable()
                path.rename(path.with_suffix(".old"))
                path.touch()
                self.assertFalse(lock.restore())
                control.assert_called_with(path, "-c", key + "=0")
            with patch.object(webcam, "_control", return_value=key + ": 0") as control:
                lock.enable()
                self.assertTrue(lock.restore())
                control.assert_called_once_with(path, "-C", key)
