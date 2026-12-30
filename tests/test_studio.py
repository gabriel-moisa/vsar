"""Non-destructive Studio tests. No network, authentication or hardware needed."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from vsar import i18n, library, updates


class Updates(unittest.TestCase):
    def setUp(self):
        self.payload = b"test package"
        self.asset = dict(name="vsar_1.2.3-1_all.deb", size=len(self.payload),
                          digest="sha256:" + hashlib.sha256(self.payload).hexdigest(),
                          browser_download_url="https://invalid.invalid/")
        self.data = {"tag_name": "v1.2.3", "assets": [self.asset]}
        for obj in (patch.object(updates, "__version__", "1.1.9"),
                    patch.object(updates, "system", return_value="deb"),
                    patch.object(i18n, "LANG", "en")):
            obj.start()
            self.addCleanup(obj.stop)

    def check(self):
        with patch.object(updates, "fetch", return_value=BytesIO(json.dumps(self.data).encode())):
            return updates.check()

    def test_select_release(self):
        release = self.check()
        self.assertTrue(release.newer)
        self.assertEqual(release.name, self.asset["name"])
        for tag in ("v1.1.9", "1.0.10"):
            self.data["tag_name"] = tag
            self.assertFalse(self.check().newer)
        for tag in ("v1.1.99-beta", "../1.0.0", "v2"):
            self.data["tag_name"] = tag
            with self.assertRaises(ValueError):
                self.check()
        self.data.update(tag_name="2.0.0", prerelease=True)
        with self.assertRaises(ValueError):
            self.check()

    def test_wrong_package(self):
        for field, value in (("name", "../vsar.deb"), ("size", updates.LIMIT + 1),
                             ("digest", None), ("digest", "sha256:ab")):
            with patch.dict(self.asset, {field: value}):
                self.assertFalse(self.check().name)

    def test_download(self):
        release = self.check()
        with tempfile.TemporaryDirectory() as root:
            with patch.object(updates, "fetch", return_value=BytesIO(self.payload)) as fetch:
                path = updates.download(release, root)
                fetch.assert_called_once_with(updates.RELEASES + "/download/v1.2.3/" + release.name)
                self.assertEqual(path.read_bytes(), self.payload)
        for bad in (b"", self.payload[:-1], b"x" * len(self.payload), self.payload + b"!"):
            with patch.object(updates, "fetch", return_value=BytesIO(bad)), \
                    patch("subprocess.run") as run:
                with self.assertRaises(ValueError):
                    updates.install(release, gui=True)
                run.assert_not_called()

    def test_cancel_before_download(self):
        with patch.object(updates, "check", return_value=self.check()), \
                patch("builtins.input", return_value=""), patch("builtins.print"), \
                patch.object(updates, "install") as install:
            self.assertEqual(updates.cli(True), 0)
            install.assert_not_called()

    def test_managers(self):
        for kind, tool in (("deb", "apt-get"), ("arch", "pacman"), ("fedora", "dnf"),
                           ("opensuse", "zypper")):
            with patch.object(updates, "system", return_value=kind):
                self.asset["name"] = updates.package_name(kind, "1.2.3")
                release = self.check()
                with patch.object(updates, "fetch", return_value=BytesIO(self.payload)), \
                        patch("os.getuid", return_value=1000), patch("subprocess.run") as run:
                    run.return_value.returncode = 0
                    updates.install(release, gui=True)
                    cmd = run.call_args.args[0]
                    self.assertEqual(cmd[:2], ["/usr/bin/pkexec", "/usr/bin/" + tool])
                    self.assertEqual(Path(cmd[-1]).name, self.asset["name"])
                    self.assertFalse(Path(cmd[-1]).exists())

    def test_language(self):
        with patch.object(i18n, "LANG", "ro"):
            self.assertEqual(i18n.tr("Settings"), "Setări")
            self.assertNotEqual(i18n.tr("Install update…"), "Install update…")
            self.assertEqual(i18n.tr("user file"), "user file")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg needed")
class Library(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.source = self.folder / "VSAR-test.webm.part"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=128x72:d=0.25",
                        "-c:v", "libvpx-vp9", "-f", "webm", self.source], check=True)

    def test_recover_copy(self):
        data = self.source.read_bytes()
        (self.folder / "VSAR-link.webm.part").symlink_to(self.source)
        (self.folder / "unrelated.webm").touch()
        self.assertEqual(library.entries(self.folder), [self.source])
        result = library.recover(self.source)
        self.assertEqual(data, self.source.read_bytes())
        self.assertNotEqual(self.source, result)
        self.assertTrue(library.thumbnail(result).startswith(b"\x89PNG"))
        self.assertIsNone(library.thumbnail(self.source))
        self.assertIn(result, library.entries(self.folder))
        self.assertTrue(library.thumbnail(Path("docs/vsar.png")))

    def test_damaged_copy(self):
        self.source.write_bytes(b"broken")
        with self.assertRaises(RuntimeError):
            library.recover(self.source)
        self.assertEqual(self.source.read_bytes(), b"broken")
        self.assertEqual(list(self.folder.iterdir()), [self.source])

    def test_replay_rotation(self):
        out = library.Replay(self.folder, "webm", 30)
        with self.assertRaises(RuntimeError):
            out.snapshot()
        for index in range(1, 21):
            part = out.path(index)
            shutil.copyfile(self.source, part)
            out.publish(part)
            if index == 2:
                with patch("os.link", side_effect=OSError):
                    snapshot = out.snapshot()
        self.assertEqual(len(out.clips), 16)
        self.assertFalse(out.path(1).with_suffix("").exists())
        target = snapshot()
        self.assertTrue(target.is_file())
        foreign = out.folder / "other"
        foreign.touch()
        out.discard_saved()
        self.assertTrue(foreign.exists())
        self.assertTrue(target.exists())
        self.assertTrue(self.source.exists())
