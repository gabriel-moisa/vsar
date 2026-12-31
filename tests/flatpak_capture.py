"""Exercise an installed bundle with the private services from integration.sh."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest

APP = "io.github.gabriel_moisa.vsar"


def host():
    from .integration import GLib, PortalStub
    from vsar import __version__

    if os.environ.get("PIPEWIRE_RUNTIME_DIR") != os.environ["HOME"]:
        raise RuntimeError("Run tests/integration.sh --flatpak on the host.")
    portal = PortalStub()
    run = ["flatpak", "run", "--user"]
    version = subprocess.check_output([*run, APP, "--version"], text=True).strip()
    if version != f"VSAR {__version__}":
        raise RuntimeError(f"Expected VSAR {__version__}, found {version}")
    # Pass the test on stdin. The app keeps its normal filesystem permissions.
    context = GLib.MainContext.default()
    with Path(__file__).open("rb") as source, subprocess.Popen(
            [*run, "--command=python3", APP, "-u", "-"], stdin=source) as child:
        while child.poll() is None:
            context.iteration(False)
            time.sleep(0.002)
        if child.returncode:
            raise SystemExit(child.returncode)
    if portal.source_type != 1:
        raise RuntimeError("The bundle did not request the virtual monitor.")


class Capture(unittest.TestCase):
    def test_installed_application(self):
        sys.path.insert(0, "/app/share/vsar")
        from vsar import compat, portal
        from vsar.window import GLib, Gtk, Window

        if Path("/.flatpak-info").is_file():
            self.assertEqual(compat.pipewire_status()[0], "info")
        app = Gtk.Application(application_id=APP)
        app.register()
        cast, _ = portal.capabilities()
        win = Window(app, cast)
        self.addCleanup(win.quit)

        def wait(predicate):
            deadline = time.monotonic() + 12
            context = GLib.MainContext.default()
            while not predicate():
                context.iteration(False)
                time.sleep(0.002)
                if time.monotonic() > deadline:
                    self.fail(f"{win.state}: {win.info.get_text()}")

        win.folder = compat.videos()
        win.folder.mkdir(parents=True, exist_ok=True)
        win._show_folder()
        win.present()
        win.video.set_selected(0)
        win.format.set_selected(0)
        win.delay.set_selected(0)
        win.system.set_active(True)
        win.microphone.set_active(True)
        win.studio.separate.set_active(True)
        win.action.emit("clicked")
        wait(lambda: win.state == "recording")
        wait(lambda: win.clock.get_text() >= "00:00:01")
        win.pause.emit("clicked")
        self.assertEqual(win.state, "paused")
        until = time.monotonic() + 0.35
        wait(lambda: time.monotonic() >= until)
        win.pause.emit("clicked")
        wait(lambda: win.clock.get_text() >= "00:00:02")
        elapsed = time.monotonic() - win.begin
        win.action.emit("clicked")
        wait(lambda: win.state == "idle")
        self.assertTrue(win.last and win.last.is_file(), win.info.get_text())
        data = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "stream=codec_name:format=duration",
            "-of", "json", win.last]))
        self.assertCountEqual([s["codec_name"] for s in data["streams"]], ["vp9", "opus", "opus"])
        self.assertAlmostEqual(float(data["format"]["duration"]), elapsed, delta=0.25)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", win.last,
                        "-map", "0", "-f", "null", "-"], check=True)


if __name__ == "__main__":
    if Path("/.flatpak-info").is_file():
        unittest.main()
    else:
        host()
