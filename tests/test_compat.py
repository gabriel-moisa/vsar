"""Non-capturing checks for degraded installations."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from vsar import compat, media


class Compatibility(unittest.TestCase):
    def test_missing_python_modules(self):
        with patch("vsar.compat.dependencies", return_value=["python3-gi"]):
            self.assertEqual(compat.report()[-1], ("stop", "Required dependencies", "python3-gi"))

    def test_unavailable_optional_features(self):
        with patch("vsar.compat.cairo_available", return_value=False):
            self.assertEqual(compat.video_modes({"AvailableSourceTypes": 3}), ["Screen", "Window"])
        self.assertEqual(compat.video_modes({"AvailableSourceTypes": 2}), ["Window"])
        self.assertEqual(compat.video_modes({"AvailableSourceTypes": 4}), [])
        with patch.dict(os.environ, PATH=""):
            self.assertIn("pulseaudio-utils", compat.audio_issue())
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
