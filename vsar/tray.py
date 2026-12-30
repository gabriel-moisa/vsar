"""StatusNotifierItem for GTK 4, using the session bus and a native D-Bus menu."""
from .i18n import tr
from functools import lru_cache
import math
import sys

from .packages import package

import gi
from gi.repository import Gio, GLib

WATCHER = "org.kde.StatusNotifierWatcher"
WATCH_PATH = "/StatusNotifierWatcher"
ITEM = "org.kde.StatusNotifierItem"
PATH = "/StatusNotifierItem"
MENU = "/VSARMenu"
PROPERTIES = "org.freedesktop.DBus.Properties"
XML = f"""
<node>
  <interface name="{ITEM}">
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconPixmap" type="a(iiay)" access="read"/>
    <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
    <property name="XAyatanaLabel" type="s" access="read"/>
    <property name="XAyatanaLabelGuide" type="s" access="read"/>
    <method name="Activate"><arg type="i"/><arg type="i"/></method>
    <method name="SecondaryActivate"><arg type="i"/><arg type="i"/></method>
    <method name="ContextMenu"><arg type="i"/><arg type="i"/></method>
    <signal name="NewIcon"/>
    <signal name="NewTitle"/>
    <signal name="NewToolTip"/>
    <signal name="XAyatanaNewLabel"><arg type="s"/><arg type="s"/></signal>
  </interface>
</node>"""


def libraries():
    gi.require_version("Dbusmenu", "0.4")
    from gi.repository import Dbusmenu
    import cairo
    return Dbusmenu, cairo


def check():
    try:
        libraries()
    except (ValueError, ImportError):
        return False, package("Install gir1.2-dbusmenu-glib-0.4 and python3-cairo.",
                              "Install libdbusmenu-glib and python-cairo.")
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        result = bus.call_sync(WATCHER, WATCH_PATH, PROPERTIES, "Get",
                               GLib.Variant("(ss)", (WATCHER, "IsStatusNotifierHostRegistered")),
                               None, Gio.DBusCallFlags.NO_AUTO_START, 1500, None)
        if result.unpack()[0]:
            return True, tr("StatusNotifier host available")
    except GLib.Error:
        pass
    return False, "No tray host detected. On GNOME, enable AppIndicators."


@lru_cache(maxsize=4)
def icon(state):
    """Draw a hollow ring, a busy bar or a solid red disc in network-order ARGB."""
    _, cairo = libraries()
    images = []
    for size in (22, 44):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
        pen = cairo.Context(surface)
        pen.scale(size / 22, size / 22)
        pen.set_source_rgb(0.09, 0.11, 0.16)
        pen.arc(11, 11, 10, 0, math.tau)
        pen.fill()
        pen.set_source_rgb(0.92, 0.95, 1)
        pen.arc(11, 11, 8, 0, math.tau)
        pen.set_line_width(2)
        pen.stroke()
        if state == "recording":
            pen.set_source_rgb(1, 0.15, 0.22)
            pen.arc(11, 11, 6.5, 0, math.tau)
            pen.fill()
        elif state == "paused":
            pen.set_source_rgb(1, 0.75, 0.2)
            pen.rectangle(7, 6, 3, 10)
            pen.rectangle(12, 6, 3, 10)
            pen.fill()
        elif state == "busy":
            pen.set_source_rgb(1, 0.75, 0.2)
            pen.rectangle(6, 9, 10, 4)
            pen.fill()
        surface.flush()
        data = bytes(surface.get_data())
        if sys.byteorder == "little":
            data = b"".join(data[i:i+4][::-1] for i in range(0, len(data), 4))
        images.append((size, size, data))
    return GLib.Variant("a(iiay)", images)


class Tray:
    available = False

    def __init__(self, window):
        self.window = window
        self.bus = None
        self.owner = None
        try:
            menu, _ = libraries()
            bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        except (ValueError, ImportError, GLib.Error):
            return
        self.server = menu.Server.new(MENU)
        root = menu.Menuitem.new()

        def add(text, callback=None):
            entry = menu.Menuitem.new()
            entry.property_set("label", text)
            if callback:
                entry.connect("item-activated", lambda *_: callback())
            else:
                entry.property_set_bool("enabled", False)
            root.child_append(entry)
            return entry

        self.status = add("VSAR")
        add(tr("Show VSAR"), window.present)
        self.toggle = add(tr("Start recording"), self._toggle)
        self.pause = add(tr("Pause"), window._pause)
        self.mute = add(tr("Mute microphone"), window.toggle_mic)
        self.replay = add(tr("Save replay"), window.export_replay)
        add(tr("Studio"), window.studio.present)
        self.photo = add(tr("Take screenshot"), window._take_photo)
        add(tr("Open output folder"), window._open_folder)
        add(tr("Quit VSAR"), window.quit)
        self.server.set_root(root)
        self.props = {
            "Category": GLib.Variant("s", "ApplicationStatus"),
            "Id": GLib.Variant("s", "vsar"),
            "Status": GLib.Variant("s", "Active"),
            "Menu": GLib.Variant("o", MENU),
            "ItemIsMenu": GLib.Variant("b", False),
            "IconName": GLib.Variant("s", ""),
            "XAyatanaLabelGuide": GLib.Variant("s", ""),
        }
        self.bus = bus
        self.state = None
        self.update()
        info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
        self.registration = bus.register_object(PATH, info, self._activate, self._get)
        self.host_signal = bus.signal_subscribe(
            WATCHER, WATCHER, None, WATCH_PATH, None, Gio.DBusSignalFlags.NONE,
            self._host_changed)
        self.watch = Gio.bus_watch_name_on_connection(
            bus, WATCHER, Gio.BusNameWatcherFlags.NONE, self._appeared, self._lost)

    def _toggle(self):
        if self.window.action.get_sensitive():
            self.window.present()
            self.window._toggle()

    def _get(self, bus, sender, path, interface, name):
        return self.props[name]

    def _activate(self, bus, sender, path, interface, method, params, invocation):
        self.window.present()
        invocation.return_value(None)

    def _appeared(self, bus, name, owner):
        self.owner = owner

        def registered(connection, result):
            try:
                connection.call_finish(result)
            except GLib.Error:
                return
            if self.owner == owner:
                self._refresh_host()

        bus.call(owner, WATCH_PATH, WATCHER, "RegisterStatusNotifierItem",
                 GLib.Variant("(s)", (PATH,)), None, Gio.DBusCallFlags.NONE,
                 5000, None, registered)

    def _host_changed(self, bus, sender, path, interface, signal, params):
        if self.owner and signal in ("StatusNotifierHostRegistered", "StatusNotifierHostUnregistered"):
            self._refresh_host()

    def _refresh_host(self):
        owner = self.owner

        def checked(bus, result):
            try:
                active = bus.call_finish(result).unpack()[0]
            except GLib.Error:
                active = False
            if self.owner == owner:
                if active:
                    self.available = True
                else:
                    self._unavailable()

        self.bus.call(owner, WATCH_PATH, PROPERTIES, "Get",
                      GLib.Variant("(ss)", (WATCHER, "IsStatusNotifierHostRegistered")),
                      None, Gio.DBusCallFlags.NONE, 1500, None, checked)

    def _lost(self, *_):
        self.owner = None
        self._unavailable()

    def _unavailable(self):
        if self.available and not self.window.get_visible() and not self.window.closing:
            self.window.present()
        self.available = False

    def update(self):
        if not self.bus:
            return
        win = self.window
        self.toggle.property_set_bool("enabled", win.action.get_sensitive())
        self.photo.property_set_bool("enabled", win.photo.get_sensitive())
        self.replay.property_set_bool("enabled", win.replay_btn.get_visible())
        self.mute.property_set_bool("enabled", win.microphone.get_active())
        self.mute.property_set("label", tr("Unmute microphone") if win.studio.mutes[1].get_active()
                               else tr("Mute microphone"))
        if self.state == win.state:
            return
        self.state = win.state
        rec = self.state == "recording"
        self.pause.property_set_bool("enabled", rec or self.state == "paused")
        self.pause.property_set("label", tr("Resume") if self.state == "paused" else tr("Pause"))
        status = {"scheduled": tr("Scheduled"), "idle": tr("Idle"), "recording": "REC", "saving": tr("Saving"), "paused": tr("Paused"),
                  "countdown": tr("Countdown"), "starting": tr("Starting")}.get(self.state, tr("Selecting"))
        title = f"VSAR · {status}"
        self.status.property_set("label", title)
        self.toggle.property_set("label", win.action.get_label() or tr("Start recording"))
        label = "REC" if rec else ""
        changed = {
            "Title": GLib.Variant("s", title),
            "ToolTip": GLib.Variant("(sa(iiay)ss)", ("", [], "VSAR", status)),
            "IconPixmap": icon(self.state if self.state in ("idle", "recording", "paused") else "busy"),
            "XAyatanaLabel": GLib.Variant("s", label),
        }
        self.props.update(changed)
        if self.owner:
            self.bus.emit_signal(None, PATH, PROPERTIES, "PropertiesChanged",
                                 GLib.Variant("(sa{sv}as)", (ITEM, changed, [])))
            for signal in ("NewIcon", "NewTitle", "NewToolTip"):
                self.bus.emit_signal(None, PATH, ITEM, signal, None)
            self.bus.emit_signal(None, PATH, ITEM, "XAyatanaNewLabel",
                                 GLib.Variant("(ss)", (label, "")))

    def close(self):
        if self.bus:
            Gio.bus_unwatch_name(self.watch)
            self.bus.signal_unsubscribe(self.host_signal)
            self.bus.unregister_object(self.registration)
            self.bus = self.owner = None
            self.available = False
