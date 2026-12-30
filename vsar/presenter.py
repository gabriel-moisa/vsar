"""Draw in normalized coordinates on the authorized video stream."""
import math
import time

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from .i18n import tr


class Overlay:
    def __init__(self, logo="", draw=False, pointer=False):
        gi.require_foreign("cairo")
        self.logo = GdkPixbuf.Pixbuf.new_from_file_at_scale(logo, 384, 216, True) if logo else None
        self.enabled = draw
        self.pointer = pointer
        self.spot = self.flash = None
        self.lines = ()
        self.size = (640, 360)

    def pipeline(self):
        preview = ""
        if self.enabled:
            preview = (" ! tee name=feed feed. ! queue leaky=downstream max-size-buffers=1 "
                       "! videorate drop-only=true max-rate=10 ! videoscale ! videoconvert "
                       "! video/x-raw,format=RGB,width=640,pixel-aspect-ratio=1/1 "
                       "! gdkpixbufsink name=canvas sync=false async=false post-messages=false "
                       "feed. ! queue")
        return preview + " ! videoconvert ! video/x-raw,format=BGRx ! cairooverlay name=paint"

    def connect(self, pipeline):
        paint = pipeline.get_by_name("paint")
        paint.connect("caps-changed", self._caps)
        paint.connect("draw", lambda _, cr, *_args: self.render(cr, *self.size))

    def _caps(self, _, caps):
        s = caps.get_structure(0)
        self.size = s.get_value("width"), s.get_value("height")

    def render(self, cr, w, h):
        cr.save()
        if self.logo:
            pix = self.logo
            factor = min(w * .16 / pix.get_width(), h * .16 / pix.get_height())
            cr.save()
            cr.translate(w * .977 - pix.get_width() * factor, h * .025)
            cr.scale(factor, factor)
            Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0)
            cr.paint_with_alpha(.9)
            cr.restore()
        unit = max(1, min(w, h) / 360)
        cr.set_line_width(2.3 * unit)
        cr.set_line_cap(1)
        cr.set_line_join(1)
        for color, points in self.lines:
            cr.set_source_rgb(*color)
            cr.move_to(points[0][0]*w, points[0][1]*h)
            for x, y in points:
                cr.line_to(x*w, y*h)
            cr.stroke()
        spot, flash = self.spot, self.flash
        if self.pointer and spot:
            x, y = spot
            cr.set_source_rgba(1, .82, .1, .46)
            cr.arc(x*w, y*h, 12*unit, 0, math.tau)
            cr.fill()
        if self.pointer and flash:
            x, y, start = flash
            t = (time.monotonic() - start) / .55
            if t < 1:
                cr.set_source_rgba(1, .25, .1, 1-t)
                cr.arc(x*w, y*h, (10 + 26*t)*unit, 0, math.tau)
                cr.stroke()
        cr.restore()


class Board(Gtk.Window):
    def __init__(self, win, overlay):
        super().__init__(title=tr("Presentation"), transient_for=win, hide_on_close=True,
                         default_width=690, default_height=470, destroy_with_parent=True)
        self.win, self.overlay = win, overlay
        self.area = Gtk.DrawingArea(hexpand=True, vexpand=True)
        self.area.set_draw_func(self.draw)
        self.area.set_cursor_from_name("crosshair")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        row = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        self.pen = Gtk.DropDown.new_from_strings([tr(k) for k in ("Pointer", "Red", "Yellow", "Blue")])
        self.pen.set_selected(0 if overlay.pointer else 1)
        row.append(self.pen)
        for name, count in (("Undo", -1), ("Clear", 0)):
            btn = Gtk.Button(label=tr(name))
            btn.connect("clicked", lambda _, n=count: setattr(overlay, "lines", overlay.lines[:n]))
            row.append(btn)
        box.append(row)
        box.append(self.area)
        box.append(Gtk.Label(label=tr("Draw here. Keep this panel outside the captured area."), wrap=True))
        self.set_child(box)
        self.rect = (0, 0, 1, 1)
        self.drawing = False
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self.move)
        motion.connect("leave", lambda *_: setattr(overlay, "spot", None))
        self.area.add_controller(motion)
        click = Gtk.GestureClick()
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        click.connect("cancel", self.release)
        self.area.add_controller(click)
        self.timer = GLib.timeout_add(80, self.refresh)
        self.connect("hide", lambda *_: self.release())

    def release(self, *_):
        self.drawing = False
        self.overlay.spot = None

    def refresh(self):
        if not self.win.recording or not self.win.recording.pipeline:
            self.timer = None
            return False
        if self.get_visible():
            self.area.queue_draw()
        return True

    def finish(self):
        if self.timer:
            GLib.source_remove(self.timer)
        self.destroy()

    def position(self, x, y):
        left, top, w, h = self.rect
        return min(1, max(0, (x-left)/w)), min(1, max(0, (y-top)/h))

    def press(self, gesture, n, x, y):
        point = self.position(x, y)
        self.overlay.spot = point
        self.overlay.flash = (*point, time.monotonic())
        idx = self.pen.get_selected()
        self.drawing = idx != 0
        if idx:
            color = ((1, .18, .24), (1, .85, .08), (.1, .6, 1))[idx-1]
            self.overlay.lines = (*self.overlay.lines[-99:], (color, (point,)))

    def move(self, controller, x, y):
        point = self.position(x, y)
        self.overlay.spot = point
        lines = self.overlay.lines
        if self.drawing and lines:
            color, points = lines[-1]
            if len(points) < 4000:
                self.overlay.lines = (*lines[:-1], (color, (*points, point)))

    def draw(self, area, cr, width, height):
        rec = self.win.recording
        if not rec or not rec.pipeline:
            return
        pix = rec.pipeline.get_by_name("canvas").get_property("last-pixbuf")
        if not pix:
            return
        w, h = pix.get_width(), pix.get_height()
        scale = min(width/w, height/h)
        x, y = (width-w*scale)/2, (height-h*scale)/2
        self.rect = (x, y, w*scale, h*scale)
        cr.translate(x, y)
        cr.scale(scale, scale)
        Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0)
        cr.paint()
        self.overlay.render(cr, w, h)
