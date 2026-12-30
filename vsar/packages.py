"""Distribution-specific package hints without importing GTK."""
import os
import platform


def is_arch():
    try:
        info = platform.freedesktop_os_release()
    except (AttributeError, OSError):
        return os.path.isfile("/etc/arch-release")
    ids = {info.get("ID", ""), *info.get("ID_LIKE", "").split()}
    return bool(ids & {"arch", "cachyos"})


ARCH = is_arch()


def package(debian, arch):
    if ARCH:
        return arch
    if os.path.exists("/.flatpak-info"):
        return "GNOME Flatpak runtime"
    if os.path.exists("/etc/fedora-release"):
        return {"python-gobject": "python3-gobject", "python-cairo": "python3-cairo",
                "libpulse": "pulseaudio-utils", "gst-plugin-pipewire": "pipewire-gstreamer",
                "gst-plugins-good": "gstreamer1-plugins-good", "gst-plugins-base": "gstreamer1-plugins-base",
                "gstreamer": "gstreamer1", "libdbusmenu-glib": "libdbusmenu"}.get(arch, arch)
    if os.path.exists("/usr/bin/zypper"):
        return {"python-gobject": "python3-gobject", "python-cairo": "python3-gobject-cairo",
                "libpulse": "pulseaudio-utils", "gst-plugin-pipewire": "gstreamer-plugin-pipewire",
                "gst-plugins-good": "gstreamer-plugins-good", "gst-plugins-base": "gstreamer-plugins-base",
                "gstreamer": "typelib-1_0-Gst-1_0", "gtk4": "typelib-1_0-Gtk-4_0",
                "gdk-pixbuf2": "typelib-1_0-GdkPixbuf-2_0",
                "libdbusmenu-glib": "typelib-1_0-Dbusmenu-0_4"}.get(arch, arch)
    return debian


def portal_hint():
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower().split(":")
    for name, backend in (("kde", "kde"), ("gnome", "gnome"),
                          ("hyprland", "hyprland"), ("sway", "wlr")):
        if name in desktop:
            return f"Check xdg-desktop-portal and xdg-desktop-portal-{backend}."
    return "Check xdg-desktop-portal and your desktop's ScreenCast backend."
