"""Non-capturing checks. This module must work even without PyGObject."""
from .i18n import tr
import importlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from .packages import package as pkg, portal_hint


def dependencies():
    try:
        import gi
    except ImportError:
        return [pkg("python3-gi", "python-gobject")]
    missing = []
    for name, version, package in (
        ("Gtk", "4.0", pkg("gir1.2-gtk-4.0", "gtk4")),
        ("GdkPixbuf", "2.0", pkg("gir1.2-gdkpixbuf-2.0", "gdk-pixbuf2")),
        ("Gst", "1.0", pkg("gir1.2-gstreamer-1.0", "gstreamer")),
    ):
        try:
            gi.require_version(name, version)
            module = importlib.import_module("gi.repository." + name)
            if name == "Gtk" and module.get_minor_version() < 6:
                missing.append("GTK 4.6+")
        except (ValueError, ImportError, OSError):
            missing.append(package)
    return missing


def cairo_available():
    try:
        import gi
        gi.require_foreign("cairo")
        return True
    except (ImportError, ValueError):
        return False


def videos():
    from gi.repository import GLib
    base = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS)
    return (Path(base) if base else Path.home() / "Videos") / "VSAR"


def system_info():
    try:
        distro = platform.freedesktop_os_release()["PRETTY_NAME"]
    except (OSError, KeyError, AttributeError):
        distro = platform.system()
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "unknown desktop")
    session = os.environ.get("XDG_SESSION_TYPE", "unknown session")
    yield "System", f"{distro} · {platform.machine()}"
    yield "Session", f"{desktop} · {session}"
    yield "Python", f"{platform.python_version()} · {sys.executable}"
    yield "Available logical CPUs", str(len(os.sched_getaffinity(0)))
    try:
        memory = Path("/proc/meminfo").read_text().splitlines()
        available = next(x for x in memory if x.startswith("MemAvailable:"))
        yield "Available RAM", f"{int(available.split()[1])/2**20:.1f} GiB"
    except (OSError, StopIteration, ValueError):
        yield "Available RAM", "unknown"


def storage_info(folder, reserve):
    try:
        existing = folder
        while not existing.exists() and existing != existing.parent:
            existing = existing.parent
        if not existing.is_dir() or not os.access(existing, os.W_OK | os.X_OK):
            return False, f"{folder} · choose a writable folder."
        free = shutil.disk_usage(existing).free
        text = f"{folder} · {free / 2**30:.2f} " + tr("GiB free")
        if free < reserve:
            return False, text + " · at least 512 MiB required."
        return True, text
    except OSError as exc:
        return False, str(exc)


def video_modes(cast):
    types = cast.get("AvailableSourceTypes", 0)
    modes = []
    if types & 1:
        modes.append("Screen")
    if types & 2:
        modes.append("Window")
    if types & 1 and not region_issue():
        modes.append("Area")
    return modes


def pipewire_status():
    if os.path.exists("/.flatpak-info"):
        # A portal-supplied fd is enough. Probing the host socket with
        # pw-cli would warn on a working sandbox and bypass the normal path.
        return "info", "Screen capture connects through the desktop portal."
    if not shutil.which("pw-cli"):
        return "warn", f"Optional check unavailable. Install {pkg('pipewire-bin', 'pipewire')} for pw-cli."
    try:
        result = subprocess.run(["pw-cli", "info", "0"], timeout=3, capture_output=True,
                                check=True, text=True, errors="replace")
        if "PipeWire:Interface:Core" in result.stdout:
            return "ok", "Local connection available"
    except (OSError, subprocess.SubprocessError):
        pass
    return "warn", "Check the PipeWire service in your session."


def report(folder=None, display_name=None):
    rows = [("info", key, value) for key, value in system_info()]
    missing = dependencies()
    if missing:
        rows.append(("stop", "Required dependencies", ", ".join(missing)))
        return rows

    from gi.repository import Gdk, Gtk
    from . import audio, media, portal, tray, webcam

    def add(ok, name, text, required=False):
        rows.append(("ok" if ok else "stop" if required else "warn", name, text))

    rows.append(("info", "Libraries",
                 f"GTK 4.{Gtk.get_minor_version()} · {media.Gst.version_string()}"))
    if display_name is None:
        display = Gdk.Display.get_default()
        display_name = type(display).__name__ if display else ""
    add(bool(display_name), "Display", display_name or
        "Start VSAR in a local desktop session.", True)
    available, detail = tray.check()
    add(available, "System tray", detail)
    writable, storage = storage_info(folder or videos(), media.RESERVE)
    add(writable, "Output folder", storage, True)

    cast, screenshot = portal.capabilities()
    types = cast.get("AvailableSourceTypes", 0)
    add(bool(types & 3), "Video portal", f"ScreenCast v{cast.get('version', '?')}" if types & 3
        else portal_hint(), True)
    add(bool(types & 1), "Screen", "Available" if types & 1 else "Not advertised by the portal")
    add(bool(types & 2), "Window", "Available" if types & 2 else "Not advertised by the portal")
    add(bool(screenshot), "PNG", f"Screenshot v{screenshot.get('version', '?')}" if screenshot
        else "Screenshot portal unavailable.")

    missing = media.missing_elements("pipewiresrc")
    add(not missing, "PipeWire video", "GStreamer plugin installed" if not missing else
        f"Missing {pkg('gstreamer1.0-pipewire', 'gst-plugin-pipewire')}.", True)
    state, server = pipewire_status()
    rows.append((state, "PipeWire server", server))
    camera_issue = webcam.issue() or region_issue()
    add(bool(shutil.which("v4l2-ctl")), "Camera controls",
        "v4l2-ctl available" if shutil.which("v4l2-ctl") else
        "Install v4l-utils for camera resolution and frame rate controls.")
    cameras = webcam.devices()
    add(not camera_issue and bool(cameras), "Webcam", camera_issue or
        (", ".join(cameras.values()) if cameras else "No V4L2 capture device detected"))
    area = region_issue()
    add(not area and bool(types & 1), "Area", area or (
        "Preview and crop" if types & 1 else "Requires a display source."))
    sound = audio_issue()
    if sound:
        add(False, "Audio", sound)
    else:
        try:
            server = json.loads(audio.pactl("-f", "json", "info")).get("server_name")
            if server:
                rows.append(("info", "Audio server", server))
        except (ValueError, RuntimeError, AttributeError):
            pass  # Some older pactl builds only support JSON for device lists.
        for kind, title in (("sink", "System audio"), ("source", "Microphone")):
            try:
                devices = audio.available(kind)
                default = audio.pactl("get-default-" + kind)
                name = devices.get(default, ("unavailable",))[0]
                add(default in devices, title, tr("{n} devices · default {name}").format(n=len(devices), name=name))
            except RuntimeError as exc:
                add(False, title, str(exc))
    audio_formats = media.available_audio_profiles()
    add(bool(audio_formats) and not sound, "Audio only", sound or
        ", ".join(p.title for p in audio_formats) or "No audio encoder available")
    count = 0
    for profile in media.PROFILES:
        issue = media.profile_issue(profile)
        add(not issue, profile.title, issue or "Available")
        count += not issue
    if not count:
        add(False, "Recording", "No usable recording format.", True)
    return rows


def region_issue():
    from .media import missing_elements
    if not cairo_available():
        return f"Missing {pkg('python3-gi-cairo', 'python-cairo')}."
    if missing_elements("gdkpixbufsink", "videocrop"):
        return f"Check {pkg('gstreamer1.0-plugins-good', 'gst-plugins-good')}."
    return None


def audio_issue():
    from .media import missing_elements
    if not shutil.which("pactl"):
        return f"Missing pactl from {pkg('pulseaudio-utils', 'libpulse')}."
    if missing_elements("pulsesrc", "audiomixer", "audioconvert", "audioresample", "audiorate"):
        return f"Check {pkg('gstreamer1.0-plugins-base', 'gst-plugins-base')} and {pkg('gstreamer1.0-plugins-good', 'gst-plugins-good')}."
    return None


def format_report(rows):
    symbols = {"ok": "✓", "warn": "!", "stop": "✗", "info": "·"}
    return "\n".join(f"{symbols[state]}  {tr(name)} — {tr(detail)}" for state, name, detail in rows)
