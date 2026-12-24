"""Audio device menu, refreshed whenever the user opens it."""

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Pango

from .audio import available, pactl


class DeviceMenu(Gtk.MenuButton):
    def __init__(self, kind, switch):
        super().__init__(direction=Gtk.ArrowType.DOWN, valign=Gtk.Align.CENTER)
        self.kind, self.switch = kind, switch
        self.selected = None
        self.caption = Gtk.Label(label="Default", max_width_chars=15,
                                 ellipsize=Pango.EllipsizeMode.END)
        self.set_child(self.caption)
        self.set_always_show_arrow(True)
        self.set_tooltip_text("Select audio device")
        self.menu = Gtk.Popover()
        self.set_popover(self.menu)
        self.menu.connect("show", self._refresh)

    def _refresh(self, *_):
        listing = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        try:
            choices = available(self.kind)
            default = pactl("get-default-" + self.kind)
            default_name = choices.get(default, ("unavailable",))[0]
            options = [(None, f"Default · {default_name}")]
            options.extend((key, value[0]) for key, value in choices.items())
            for key, description in options:
                button = Gtk.Button()
                button.add_css_class("flat")
                title = ("✓  " if key == self.selected else "    ") + description
                button.set_child(Gtk.Label(label=title, xalign=0, max_width_chars=42,
                                           ellipsize=Pango.EllipsizeMode.END))
                button.set_tooltip_text(description + ("\n" + key if key else ""))
                button.connect("clicked", self._pick, key, description)
                listing.append(button)
        except RuntimeError as exc:
            listing.append(Gtk.Label(label=str(exc)))
        scroll = Gtk.ScrolledWindow(max_content_height=310, propagate_natural_height=True,
                                    propagate_natural_width=True, child=listing)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.menu.set_child(scroll)

    def _pick(self, button, key, description):
        self.selected = key
        self.caption.set_text(description if key else "Default")
        self.set_tooltip_text(description)
        self.switch.set_active(True)
        self.popdown()
