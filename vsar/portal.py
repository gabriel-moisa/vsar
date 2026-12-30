"""Interactive screenshot and screen sharing requests on the XDG desktop portal."""

import os
from uuid import uuid4

from gi.repository import Gio, GLib

DEST = "org.freedesktop.portal.Desktop"
ROOT = "/org/freedesktop/portal/desktop"
CAST = "org.freedesktop.portal.ScreenCast"
SCREENSHOT = "org.freedesktop.portal.Screenshot"
REQUEST = "org.freedesktop.portal.Request"
SESSION = "org.freedesktop.portal.Session"
FLAGS = Gio.DBusCallFlags.NONE


def capabilities():
    """Query both interfaces without creating sessions or taking screenshots."""
    def properties(interface):
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            reply = bus.call_sync(DEST, ROOT, "org.freedesktop.DBus.Properties",
                                  "GetAll", GLib.Variant("(s)", (interface,)),
                                  None, FLAGS, 2500, None)
            return reply.unpack()[0]
        except GLib.Error:
            return {}

    return properties(CAST), properties(SCREENSHOT)


def token():
    return GLib.Variant("s", "vsar_" + uuid4().hex)


class PortalRequest:
    def __init__(self, ready, failed):
        self.ready, self.failed = ready, failed
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.request = self.response_id = None
        self.closed = False

    def _request(self, method, signature, args, options, continuation):
        sender = self.bus.get_unique_name()[1:].replace(".", "_")
        handle = options["handle_token"] = token()
        self.request = f"{ROOT}/request/{sender}/{handle.unpack()}"
        expected = self.request

        def response(bus, sender, path, interface, signal, parameters):
            if self.closed or path != self.request:
                return
            self._forget_request()
            status, details = parameters.unpack()
            if status:
                self.failed(None if status == 1 else "The desktop portal denied capture.")
                return
            try:
                continuation(details)
            except (KeyError, IndexError, GLib.Error, OSError) as exc:
                self.failed(f"Invalid desktop portal response — {exc}")

        def subscribe():
            self.response_id = self.bus.signal_subscribe(
                DEST, REQUEST, "Response", self.request, None,
                Gio.DBusSignalFlags.NONE, response)

        def sent(bus, result):
            try:
                path, = bus.call_finish(result).unpack()
                if not self.closed and self.request == expected and path != expected:
                    self._forget_request()
                    self.request = path
                    subscribe()
            except GLib.Error as exc:
                if not self.closed:
                    self.failed(exc.message)

        # Subscribe before calling. The portal may answer immediately.
        subscribe()
        params = GLib.Variant(f"({signature}a{{sv}})", (*args, options))
        self.bus.call(DEST, ROOT, self.interface, method, params, None,
                      FLAGS, 10000, None, sent)

    def _forget_request(self):
        if self.response_id:
            self.bus.signal_unsubscribe(self.response_id)
        self.response_id = self.request = None

    def _close_handle(self, path, interface):
        self.bus.call(DEST, path, interface, "Close", None, None, FLAGS, 3000, None, None)

    def close(self):
        self.closed = True
        if self.request:
            self._close_handle(self.request, REQUEST)
        self._forget_request()


class Screenshot(PortalRequest):
    interface = SCREENSHOT

    def start(self):
        self._request("Screenshot", "s", ("",), {
            "interactive": GLib.Variant("b", True),
        }, lambda details: self.ready(details["uri"]))


class ScreenCast(PortalRequest):
    interface = CAST

    def __init__(self, ready, failed, ended):
        super().__init__(ready, failed)
        self.ended = ended
        self.session = self.fd = self.closed_id = None

    def start(self, source_type, cursor_modes=2):
        self.cursor_modes = cursor_modes
        self.source_type = source_type
        self._request("CreateSession", "", (), {"session_handle_token": token()},
                      self._created)

    def _created(self, details):
        self.session = details["session_handle"]
        self.closed_id = self.bus.signal_subscribe(
            DEST, SESSION, "Closed", self.session, None, Gio.DBusSignalFlags.NONE,
            self._session_closed)
        options = {
            "types": GLib.Variant("u", self.source_type),
            "multiple": GLib.Variant("b", False),
        }
        if self.cursor_modes & 2:
            options["cursor_mode"] = GLib.Variant("u", 2)
        self._request("SelectSources", "o", (self.session,), options, self._selected)

    def _selected(self, details):
        self._request("Start", "os", (self.session, ""), {}, self._started)

    def _started(self, details):
        self.node, self.properties = details["streams"][0]
        self.open_remote()

    def open_remote(self):
        # A preview and a recording each need a fresh PipeWire connection.
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

        def connected(bus, result):
            try:
                reply, fds = bus.call_with_unix_fd_list_finish(result)
                if not self.closed:
                    self.fd = fds.get(reply.unpack()[0])
                    self.ready(self.fd, self.node, self.properties.get("pipewire-serial"))
            except (GLib.Error, OSError) as exc:
                if not self.closed:
                    self.failed(str(exc))

        self.bus.call_with_unix_fd_list(
            DEST, ROOT, CAST, "OpenPipeWireRemote",
            GLib.Variant("(oa{sv})", (self.session, {})), None, FLAGS,
            10000, None, None, connected)

    def _session_closed(self, *_):
        self.session = None
        if not self.closed:
            self.ended()

    def close(self):
        if self.closed:
            return
        super().close()
        if self.closed_id:
            self.bus.signal_unsubscribe(self.closed_id)
        if self.session:
            self._close_handle(self.session, SESSION)
        if self.fd is not None:
            os.close(self.fd)


class Shortcuts(PortalRequest):
    """Only use shortcuts the desktop explicitly grants to this session."""
    interface = "org.freedesktop.portal.GlobalShortcuts"

    def __init__(self, actions, ready, failed):
        super().__init__(ready, failed)
        self.actions = actions
        self.session = self.activation = self.ended = None

    def start(self):
        self._request("CreateSession", "", (), {"session_handle_token": token()}, self._created)

    def _created(self, details):
        self.session = details["session_handle"]
        self.activation = self.bus.signal_subscribe(
            DEST, self.interface, "Activated", ROOT, None, Gio.DBusSignalFlags.NONE,
            self._activated)
        self.ended = self.bus.signal_subscribe(
            DEST, SESSION, "Closed", self.session, None, Gio.DBusSignalFlags.NONE,
            self._ended)
        shortcuts = [(key, {"description": GLib.Variant("s", description),
                            "preferred_trigger": GLib.Variant("s", trigger)})
                     for key, (description, trigger, _) in self.actions.items()]
        self._request("BindShortcuts", "oa(sa{sv})s", (self.session, shortcuts, ""), {},
                      lambda result: self.ready(result["shortcuts"]))

    def _activated(self, bus, sender, path, interface, signal, params):
        session, key, *_ = params.unpack()
        if not self.closed and session == self.session and key in self.actions:
            self.actions[key][2]()

    def _ended(self, *_):
        self.session = None
        if not self.closed:
            self.failed(None)

    def close(self):
        if self.closed:
            return
        super().close()
        for subscription in (self.activation, self.ended):
            if subscription:
                self.bus.signal_unsubscribe(subscription)
        if self.session:
            self._close_handle(self.session, SESSION)
