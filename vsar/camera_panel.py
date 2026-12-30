"""Camera device and live picture-in-picture placement controls."""
from .i18n import tr
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk

from . import webcam


class CameraPanel(Gtk.Window):
    def __init__(self, parent):
        super().__init__(title=tr("Webcam · VSAR"), transient_for=parent, hide_on_close=True,
                         destroy_with_parent=True, default_width=400)
        self.parent_window = parent
        self.layout = webcam.Layout()
        self.devices = {}
        self.modes = {}
        self.resolutions = [None]
        self.inspected = None
        self.timer = None
        self.origin = None
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                      margin_top=16, margin_bottom=16, margin_start=16, margin_end=16)
        self.set_child(box)
        row = Gtk.Box(spacing=8)
        self.selector = Gtk.DropDown(hexpand=True)
        self.selector.connect("notify::selected", self._changed)
        row.append(self.selector)
        self.reload = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text=tr("Refresh cameras"))
        self.reload.connect("clicked", self.refresh)
        row.append(self.reload)
        box.append(row)
        options = Gtk.Box(spacing=8)
        options.append(Gtk.Label(label=tr("Camera input"), hexpand=True, xalign=0))
        self.quality = Gtk.DropDown.new_from_strings([tr("Auto")])
        self.quality.connect("notify::selected", self._quality_changed)
        options.append(self.quality)
        box.append(options)
        self.fixed = Gtk.CheckButton(label=tr("Fixed frame rate"), visible=False,
            tooltip_text=tr("Temporarily stop auto-exposure from reducing the frame rate. "
                         "The image may be darker in low light."))
        box.append(self.fixed)
        self.mode_info = Gtk.Label(wrap=True, xalign=0, max_width_chars=44)
        box.append(self.mode_info)
        parent.fps.connect("notify::selected", self._refresh_sizes)
        self.canvas = Gtk.DrawingArea(content_width=352, content_height=198)
        self.canvas.set_draw_func(self._draw)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._begin)
        drag.connect("drag-update", self._drag)
        self.canvas.add_controller(drag)
        box.append(self.canvas)
        self.hint = Gtk.Label(wrap=True, xalign=0, max_width_chars=44)
        box.append(self.hint)
        self.controls = Gtk.Box(spacing=10)
        self.controls.append(Gtk.Label(label=tr("Size")))
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 12, 55, 1)
        scale.set_value(25)
        scale.set_hexpand(True)
        scale.connect("value-changed", self._resize)
        self.controls.append(scale)
        self.size = Gtk.Label(label="25%")
        self.controls.append(self.size)
        box.append(self.controls)
        self.connect("show", self._show)
        self.connect("hide", self._hide)
        self.refresh()

    def refresh(self, *_):
        previous = self.selected
        self.inspected = None
        self.devices = webcam.devices()
        self.selector.set_model(Gtk.StringList.new(list(self.devices.values()) or [tr("No camera detected")]))
        if previous in self.devices:
            self.selector.set_selected(list(self.devices).index(previous))
        self._changed()

    @property
    def selected(self):
        index = self.selector.get_selected()
        return list(self.devices)[index] if index < len(self.devices) else None

    def _changed(self, *_):
        win = self.parent_window
        name = self.devices.get(self.selected, tr("No camera"))
        win.cam_label.set_text(name)
        win.cam_button.set_tooltip_text(name + " · Camera settings")

        if self.get_visible() and win.state == "idle":
            self._inspect()

    def _inspect(self):
        if self.inspected == self.selected and self.selected:
            return
        self.inspected = self.selected
        self.modes, supported = webcam.capabilities(self.selected)
        self.fixed.set_active(False)
        self.fixed.set_visible(supported)
        self._refresh_sizes(reset=True)

    @property
    def resolution(self):
        idx = self.quality.get_selected()
        return self.resolutions[idx] if idx < len(self.resolutions) else None

    def _refresh_sizes(self, *_, reset=False):
        previous = None if reset else self.resolution
        fps = self.parent_window.frame_rate
        modes = self.modes.get(fps, {})
        sizes = sorted(modes, key=lambda pair: pair[0]*pair[1], reverse=True)
        self.resolutions = [None] + [(w, h, modes[w, h]) for w, h in sizes]
        self.quality.set_model(Gtk.StringList.new([tr("Auto")] + [f"{w} × {h}" for w, h in sizes]))
        selected = previous[:2] if previous else None
        self.quality.set_selected(1 + sizes.index(selected) if selected in sizes else 0)
        self._quality_changed()
        self.sync()

    def _quality_changed(self, *_):
        if self.resolution and self.resolution[0] > 2560:
            text = tr("4K needs more CPU and disk space. Try H.264 and check the camera rate.")
        elif self.resolution:
            text = tr("Camera input only. The overlay keeps the size of the selected desktop source.")
        elif len(self.resolutions) > 1:
            text = tr("Auto prefers 1280 × 720. Available sizes depend on the selected frame rate.")
        elif not self.selected:
            text = tr("Connect a camera and click Refresh.")
        else:
            text = tr("No exact sizes detected. Auto will negotiate a compatible mode.")
        self.mode_info.set_text(text)

    def _show(self, *_):
        if self.parent_window.state == "idle":
            self._inspect()
        self.sync()
        self.timer = GLib.timeout_add(100, self._redraw)

    def _hide(self, *_):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None

    def _redraw(self):
        self.canvas.queue_draw()
        return True

    def sync(self):
        win = self.parent_window
        self.solo = win.camera_only
        self.selector.set_sensitive(win.state == "idle")
        self.reload.set_sensitive(win.state == "idle")
        self.quality.set_sensitive(win.state == "idle" and len(self.resolutions) > 1)
        self.fixed.set_sensitive(win.state == "idle")
        self.controls.set_visible(not self.solo)
        self.canvas.set_cursor_from_name("default" if self.solo else "move")
        if win.state == "recording":
            hint = tr("Live camera") if self.solo else tr("Drag the camera to move it in your recording.")
        elif self.solo:
            hint = tr("The camera starts after the countdown. No desktop video is recorded.")
        else:
            hint = tr("Drag the tile to position it. Turn on the Webcam switch to include it in your recording.")
        self.hint.set_text(hint)
        self.canvas.queue_draw()

    def _rectangle(self, width, height):
        fw, fh = self.layout.frame
        scale = min(width / fw, height / fh)
        w, h = round(fw * scale), round(fh * scale)
        left, top = (width - w) / 2, (height - h) / 2
        return left, top, w, h

    def _draw(self, widget, cr, width, height):
        cr.set_source_rgb(0.06, 0.07, 0.10)
        cr.paint()
        left, top, w, h = self._rectangle(width, height)
        cr.translate(left, top)
        cr.set_source_rgb(0.17, 0.20, 0.28)
        cr.rectangle(0, 0, w, h)
        cr.fill()
        rec = self.parent_window.recording
        image = None
        if rec and rec.pipeline:
            monitor = rec.pipeline.get_by_name("monitor")
            if monitor:
                image = monitor.get_property("last-pixbuf")
        if self.solo:
            x, y = 0, 0
            if image:
                cw, ch = image.get_width(), image.get_height()
                scale = min(w / cw, h / ch)
                x, y = (w - cw * scale)/2, (h - ch * scale)/2
                w, h = cw * scale, ch * scale
        else:
            x, y, w, h = self.layout.rect(w, h)
        cr.translate(x, y)
        if image:
            cr.scale(w / image.get_width(), h / image.get_height())
            Gdk.cairo_set_source_pixbuf(cr, image, 0, 0)
            cr.paint()
        else:
            cr.set_source_rgb(0.38, 0.58, 0.94)
            cr.rectangle(0, 0, w, h)
            cr.fill()
            cr.set_source_rgb(1, 1, 1)
            cr.arc(w/2, h/2, min(w, h)*0.20, 0, 6.2832)
            cr.stroke()

    def _begin(self, gesture, x, y):
        left, top, w, h = self._rectangle(self.canvas.get_width(), self.canvas.get_height())
        tx, ty, tw, th = self.layout.rect(w, h)
        self.origin = None
        if not self.solo and tx <= x-left <= tx+tw and ty <= y-top <= ty+th:
            self.origin = tx, ty, w-tw, h-th

    def _drag(self, gesture, dx, dy):
        if self.origin:
            x, y, dw, dh = self.origin
            self.layout.x = min(1, max(0, (x + dx) / max(1, dw)))
            self.layout.y = min(1, max(0, (y + dy) / max(1, dh)))
            self._apply()

    def _resize(self, scale):
        self.layout.scale = scale.get_value()/100
        self.size.set_text(f"{scale.get_value():.0f}%")
        self._apply()

    def _apply(self):
        rec = self.parent_window.recording
        if rec and rec.pipeline:
            mixer = rec.pipeline.get_by_name("picture")
            if mixer:
                self.layout.apply(mixer)
        self.canvas.queue_draw()
