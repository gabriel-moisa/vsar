"""Select a rectangle in source pixels from a scaled monitor preview."""
from .i18n import tr

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_foreign("cairo")
from gi.repository import Gdk, Gtk


class RegionPicker(Gtk.Window):
    def __init__(self, parent, image, selected, cancel):
        super().__init__(transient_for=parent, modal=True, title=tr("Select an area"),
                         default_width=920, default_height=600)
        self.image = image
        self.width, self.height = image.get_width(), image.get_height()
        self.start = self.rect = None
        self.selected, self.cancel = selected, cancel
        bar = Gtk.HeaderBar(show_title_buttons=False)
        self.size = Gtk.Label(label=tr("Drag to select an area"))
        bar.set_title_widget(self.size)
        discard = Gtk.Button(label=tr("Cancel"))
        discard.connect("clicked", lambda *_: self.close())
        bar.pack_start(discard)
        self.accept = Gtk.Button(label=tr("Use area"), sensitive=False)
        self.accept.add_css_class("suggested-action")
        self.accept.connect("clicked", self._accept)
        bar.pack_end(self.accept)
        self.set_titlebar(bar)
        self.canvas = Gtk.DrawingArea()
        self.canvas.set_draw_func(self._draw)
        self.canvas.set_cursor_from_name("crosshair")
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._begin)
        drag.connect("drag-update", self._update)
        drag.connect("drag-end", self._update)
        self.canvas.add_controller(drag)
        self.set_child(self.canvas)
        self.connect("close-request", self._cancel)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)

    def _key(self, controller, key, code, mods):
        if key == Gdk.KEY_Escape:
            self.close()
            return True
        if key == Gdk.KEY_Return and self.accept.get_sensitive():
            self._accept()
            return True
        return False

    def _cancel(self, *_):
        self.cancel()
        return True

    def _accept(self, *_):
        if self.accept.get_sensitive():
            self.selected((self.width, self.height, *self.rect))

    def transform(self):
        w, h = self.canvas.get_width(), self.canvas.get_height()
        scale = min(w / self.width, h / self.height)
        return scale, (w - self.width*scale)/2, (h - self.height*scale)/2

    def _pixel(self, x, y):
        scale, left, top = self.transform()
        return (max(0, min(self.width, round((x-left)/scale))),
                max(0, min(self.height, round((y-top)/scale))))

    def _begin(self, gesture, x, y):
        self.start = x, y
        self._update(gesture, 0, 0)

    def _update(self, gesture, dx, dy):
        x, y = self.start
        x1, y1 = self._pixel(x, y)
        x2, y2 = self._pixel(x+dx, y+dy)
        w, h = abs(x1-x2), abs(y1-y2)
        self.rect = min(x1, x2), min(y1, y2), w, h
        valid = w >= 16 and h >= 16
        self.accept.set_sensitive(valid)
        self.size.set_text(f"{w} × {h} px" if valid else tr("Select at least 16 × 16 px"))
        self.canvas.queue_draw()

    def _draw(self, canvas, cr, width, height):
        cr.set_source_rgb(0.06, 0.07, 0.1)
        cr.paint()
        scale, left, top = self.transform()
        cr.translate(left, top)
        cr.scale(scale, scale)
        Gdk.cairo_set_source_pixbuf(cr, self.image, 0, 0)
        cr.paint()
        if self.rect:
            x, y, w, h = self.rect
            cr.set_source_rgba(0, 0, 0, 0.57)
            cr.rectangle(0, 0, self.width, self.height)
            cr.rectangle(x, y+h, w, -h)
            cr.fill()
            cr.set_source_rgb(1, 0.42, 0.45)
            cr.set_line_width(2/scale)
            cr.rectangle(x, y, w, h)
            cr.stroke()
