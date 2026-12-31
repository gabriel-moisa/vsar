"""Recording options and the local recordings library."""
from datetime import datetime
import time
from pathlib import Path
from threading import Thread

from gi.repository import Gio, GLib, Gtk, GdkPixbuf, Pango

from . import __version__, library, portal, preferences, updates
from .i18n import tr, LANGUAGES

QUALITIES = (0, 1000000, 4000000, 8000000, -1)
LENGTHS = (0, 30, 60, 120)
THEMES = ("system", "dark", "light")


def set_color_scheme(theme):
    """Apply the Studio choice to this process, respecting GTK_THEME."""
    if GLib.getenv("GTK_THEME"):
        return
    settings = Gtk.Settings.get_default()
    scheme = "gtk-interface-color-scheme"
    if not settings.find_property(scheme):
        if theme == "system":
            settings.reset_property("gtk-application-prefer-dark-theme")
        else:
            settings.set_property("gtk-application-prefer-dark-theme", theme == "dark")
        return
    # GTK 4.22 can unload an external theme's resources (e.g. Yaru) when
    # changing the scheme. Change it only while GTK's built-in theme is active.
    if theme == "system":
        settings.reset_property(scheme)
        settings.reset_property("gtk-theme-name")
    else:
        settings.set_property("gtk-theme-name", "Default")
        settings.set_property(scheme, getattr(Gtk.InterfaceColorScheme, theme.upper()))


def async_result(job, done):
    def run():
        try:
            result = job()
        except Exception as exc:
            GLib.idle_add(done, None, str(exc))
        else:
            GLib.idle_add(done, result, None)
    Thread(target=run, daemon=True).start()


def column():
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                   margin_top=16, margin_bottom=16, margin_start=16, margin_end=16)


def line(box, name, widget):
    row = Gtk.Box(spacing=10)
    row.append(Gtk.Label(label=tr(name), hexpand=True, xalign=0, wrap=True))
    widget.set_valign(Gtk.Align.CENTER)
    widget.update_property([Gtk.AccessibleProperty.LABEL], [tr(name)])
    row.append(widget)
    box.append(row)
    return widget


def button(name, handler):
    btn = Gtk.Button(label=tr(name))
    btn.connect("clicked", handler)
    return btn


def drop(box, title, values, index=0):
    widget = Gtk.DropDown.new_from_strings([tr(k) for k in values])
    widget.set_selected(index)
    return line(box, title, widget)


def page(book, title):
    box = column()
    scroll = Gtk.ScrolledWindow(child=box, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
    book.append_page(scroll, Gtk.Label(label=tr(title)))
    return box


def note(box, text):
    label = Gtk.Label(label=tr(text), xalign=0, wrap=True, max_width_chars=50)
    label.add_css_class("dim-label")
    box.append(label)
    return label


class Studio(Gtk.Window):
    def __init__(self, win):
        super().__init__(title=tr("Studio") + " · VSAR " + __version__, transient_for=win,
                         default_width=548, default_height=550, destroy_with_parent=True,
                         hide_on_close=True)
        self.win = win
        self.shortcuts = None
        self.chooser = None
        self.logo = ""
        self.generation = 0
        self.book = Gtk.Notebook(scrollable=True)
        self.set_child(self.book)
        self.capture = box = page(self.book, "Capture")
        self.quality = drop(box, "Video quality", ("Default", "Economy", "Standard", "High", "Custom"))
        self.rate = line(box, "Custom · kbit/s", Gtk.SpinButton.new_with_range(250, 50000, 250))
        self.rate.set_value(4000)
        self.quality.connect("notify::selected", lambda *_: self.rate.set_sensitive(
            self.quality.get_selected() == 4))
        self.rate.set_sensitive(False)
        note(box, "Economy 1 Mbps · Standard 4 Mbps · High 8 Mbps")
        self.duration = line(box, "Stop after (minutes)", Gtk.SpinButton.new_with_range(0, 1440, 1))
        note(box, "0 disables the limit. Paused time is excluded.")
        self.minimize = line(box, "Minimize on start", Gtk.Switch())
        self.replay = drop(box, "Replay buffer", ("Off", "30 s", "60 s", "120 s"))
        note(box, "Replay replaces normal recording. Use WebM and Single file. Save recent complete segments with Ctrl+B. Stop saves the last buffer.")
        self.when = line(box, "Schedule · local time", Gtk.Entry(placeholder_text="YYYY-MM-DD HH:MM"))
        self.when.set_width_chars(17)
        self.arm = button("Schedule start", self.schedule)
        box.append(self.arm)
        note(box, "Keep VSAR running. The desktop may ask you to select a screen at the scheduled time.")

        box = page(self.book, "Audio")
        self.separate = line(box, "Separate audio tracks", Gtk.Switch())
        note(box, "With both inputs enabled, track 1 is system audio and track 2 is the microphone.")
        self.volumes, self.mutes = [], []
        for i, name in enumerate(("System audio", "Microphone")):
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 200, 1)
            scale.set_value(100)
            scale.set_draw_value(True)
            scale.set_digits(0)
            scale.set_size_request(210, -1)
            scale.connect("value-changed", self.volume_changed, i)
            self.volumes.append(line(box, name + " (%)", scale))
            mute = Gtk.Switch()
            mute.connect("notify::active", lambda _, prop, idx=i: self.volume_changed(None, idx))
            self.mutes.append(line(box, "Mute system audio" if not i else "Mute microphone", mute))
        note(box, "Levels affect the recording only. You can change them while recording.")

        self.effects = box = page(self.book, "Effects")
        self.drawing = line(box, "Live drawing panel", Gtk.Switch())
        self.pointer = line(box, "Highlight pointer and clicks", Gtk.Switch())
        note(box, "Move or click in the presentation preview to highlight a point in the video. Draw with a colored pen. Keep the preview outside the recorded area.")
        self.logo_btn = button("Select PNG logo", self.select_logo)
        box.append(self.logo_btn)
        self.logo_text = note(box, "")
        box.append(button("Remove logo", lambda *_: self.set_logo("")))
        note(box, "The logo appears in the upper right of the video.")

        box = page(self.book, "Settings")
        self.theme = drop(box, "Appearance", ("System", "Dark", "Light"))
        self.theme.connect("notify::selected", self.apply_theme)
        self.language = drop(box, "Language", ("System", "English", "Română"))
        note(box, "Restart VSAR to change the language.")
        self.bind = button("Enable global shortcuts", self.bind_keys)
        box.append(self.bind)
        self.key_text = note(box, "The desktop must support the GlobalShortcuts portal.")
        self.release = None
        self.auto = line(box, "Check at startup once a day", Gtk.Switch())
        self.check_btn = button("Check for updates", self.check)
        box.append(self.check_btn)
        self.update = note(box, "Checks stable releases on GitHub. Installation needs your confirmation.")
        self.install_btn = button("Install update…", self.confirm_update)
        self.install_btn.set_visible(False)
        box.append(self.install_btn)
        box.append(Gtk.LinkButton.new_with_label(updates.RELEASES, tr("View releases")))
        self.files = page(self.book, "History")
        self.files.append(button("Refresh", self.refresh))
        self.summary = note(self.files, "")
        self.items = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.files.append(self.items)
        self.book.connect("switch-page", self.changed)
        self.connect("show", lambda *_: self.sync())
        self.connect("hide", lambda *_: win._save_preferences())
        self.more = button("Show more", self.more_files)
        self.files.append(self.more)
        self.more.set_visible(False)
        data = preferences.read()
        self.restore(data)
        self.auto.set_active(data.get("auto_update") == 1)
        self.checked = data.get("checked") if type(data.get("checked")) is int else 0
        if self.auto.get_active() and not 0 <= time.time() - self.checked < 86400:
            GLib.idle_add(self.check)

    @property
    def bitrate(self):
        value = QUALITIES[self.quality.get_selected()]
        return value if value >= 0 else self.rate.get_value_as_int() * 1000

    @property
    def replay_seconds(self):
        return LENGTHS[self.replay.get_selected()]

    def values(self):
        return {"auto_update": int(self.auto.get_active()), "checked": self.checked,
                "language": LANGUAGES[self.language.get_selected()],
                "theme": THEMES[self.theme.get_selected()], "quality": self.quality.get_selected(),
                "bitrate": self.rate.get_value_as_int(), "minimize": int(self.minimize.get_active()),
                "separate": int(self.separate.get_active()), "logo": self.logo,
                "system_gain": int(self.volumes[0].get_value()), "mic_gain": int(self.volumes[1].get_value())}

    def restore(self, data):
        if data.get("language") in LANGUAGES:
            self.language.set_selected(LANGUAGES.index(data["language"]))
        # Starting in System mode leaves the desktop theme untouched.
        theme = data.get("theme")
        self.theme.set_selected(THEMES.index(theme if theme in THEMES else "dark"))
        if data.get("quality") in range(len(QUALITIES)):
            self.quality.set_selected(data["quality"])
        for key, widget, low, high in (("bitrate", self.rate, 250, 50000),
                                       ("system_gain", self.volumes[0], 0, 200),
                                       ("mic_gain", self.volumes[1], 0, 200)):
            if data.get(key) in range(low, high+1):
                widget.set_value(data[key])
        self.minimize.set_active(data.get("minimize") == 1)
        self.separate.set_active(data.get("separate") == 1)
        logo = data.get("logo")
        if isinstance(logo, str) and logo and Path(logo).is_absolute():
            try:
                if Path(logo).is_file():
                    self.set_logo(logo)
            except OSError:
                pass

    def apply_theme(self, *_):
        theme = THEMES[self.theme.get_selected()]
        set_color_scheme(theme)
        for widget in (self.win, self, self.win.panel):
            if theme == "dark":
                widget.add_css_class("vsar-dark")
            else:
                widget.remove_css_class("vsar-dark")

    def sync(self):
        idle = self.win.state == "idle"
        self.effects.set_sensitive(idle)
        self.capture.set_sensitive(idle)
        self.separate.set_sensitive(idle)
        self.install_btn.set_sensitive(idle and not self.win.updating)
        if self.book.get_current_page() == 4:
            self.refresh()

    def changed(self, book, page, index):
        if index == 4:
            self.refresh()

    def volume_changed(self, _, idx):
        if self.win.tray:
            self.win.tray.update()
        if self.win.recording and idx < len(self.mutes):
            switches = [self.win.system, self.win.microphone]
            if switches[idx].get_active():
                self.win.recording.set_volume(int(idx and switches[0].get_active()),
                    self.volumes[idx].get_value()/100, self.mutes[idx].get_active())

    def schedule(self, *_):
        try:
            moment = datetime.strptime(self.when.get_text().strip(), "%Y-%m-%d %H:%M")
            if moment <= datetime.now():
                raise ValueError
        except ValueError:
            self.when.set_placeholder_text("YYYY-MM-DD HH:MM")
            self.when.set_text("")
            self.arm.set_label(tr("Enter a future date and time"))
            return
        self.arm.set_label(tr("Schedule start"))
        self.win.schedule(moment)
        self.close()

    def set_logo(self, path):
        self.logo = path
        self.logo_text.set_text(Path(path).name if path else tr("No logo"))

    def select_logo(self, *_):
        chooser = Gtk.FileChooserNative.new(tr("Select PNG logo"), self, Gtk.FileChooserAction.OPEN,
                                            tr("Open"), tr("Cancel"))
        png = Gtk.FileFilter()
        png.add_mime_type("image/png")
        chooser.add_filter(png)

        def selected(dialog, result):
            if result == Gtk.ResponseType.ACCEPT and dialog.get_file():
                path = dialog.get_file().get_path()
                if path and self.win.state == "idle":
                    self.set_logo(path)
            dialog.destroy()
            self.chooser = None
        self.chooser = chooser
        chooser.connect("response", selected)
        chooser.show()

    def check(self, widget=None):
        if not self.check_btn.get_sensitive() or self.win.closing:
            return
        self.check_btn.set_sensitive(False)
        self.install_btn.set_visible(False)
        self.update.set_text(tr("Checking…"))

        def complete(result, error):
            if self.win.closing:
                return
            self.check_btn.set_sensitive(True)
            self.release = result
            if error:
                self.update.set_text(tr("Update check failed") + " · " + error)
                return
            self.checked = int(time.time())
            self.win._save_preferences()
            self.update.set_text(result.status())
            self.install_btn.set_visible(bool(result.newer and result.name))
            self.win.studio_btn.set_label(tr("Studio") + (" ↑" if result.newer else ""))
            if not widget and result.newer and self.win.state == "idle":
                self.win.info.set_text(tr("New release available") + " · " + result.tag + " · Studio")
        async_result(updates.check, complete)

    def confirm_update(self, *_):
        release = self.release
        if not release or not release.name or self.win.state != "idle" or self.win.updating:
            return
        dialog = Gtk.MessageDialog(transient_for=self, modal=True,
            text=tr("Install VSAR {tag}?").format(tag=release.tag),
            secondary_text=release.name + "\n" + tr("Download from GitHub, verify SHA-256 and open the system installer."))
        dialog.add_button(tr("Cancel"), Gtk.ResponseType.CANCEL)
        dialog.add_button(tr("Install"), Gtk.ResponseType.ACCEPT)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)

        def response(dialog, answer):
            dialog.destroy()
            if (answer != Gtk.ResponseType.ACCEPT or self.win.state != "idle"
                    or self.win.shot or self.win.updating):
                return
            self.win.updating = True
            self.win._sensitivity()
            self.install_btn.set_sensitive(False)
            self.check_btn.set_sensitive(False)
            self.update.set_text(tr("Verifying and installing…"))
            async_result(lambda: updates.install(release, gui=True), done)

        def done(bundle, error):
            self.win.updating = False
            self.win._sensitivity()
            self.install_btn.set_sensitive(True)
            self.check_btn.set_sensitive(True)
            if error:
                self.update.set_text(tr("Update failed") + " · " + error)
                return
            if bundle:
                self.win._launch(bundle)
                self.update.set_text(tr("Finish installation in your software center."))
                return
            self.install_btn.set_visible(False)
            self.win.studio_btn.set_label(tr("Studio"))
            self.update.set_text(tr("Update installed. Restart VSAR."))
            self.win.info.set_text(tr("Update installed. Restart VSAR."))

        dialog.connect("response", response)
        dialog.present()

    def bind_keys(self, *_):
        if self.shortcuts:
            self.disconnect_keys()
            return
        actions = {
            "record": (tr("Start or stop recording"), "CTRL+SHIFT+r", self.win._toggle),
            "pause": (tr("Pause or resume"), "CTRL+SHIFT+p", self.win._pause),
            "mute": (tr("Mute microphone"), "CTRL+SHIFT+m", self.win.toggle_mic),
            "replay": (tr("Save replay"), "CTRL+SHIFT+b", self.win.export_replay),
        }

        def bound(shortcuts):
            if not shortcuts:
                self.disconnect_keys()
                return
            self.key_text.set_text("\n".join(f"{actions[key][0]} · {props.get('trigger_description', key)}"
                                             for key, props in shortcuts if key in actions))
        try:
            self.shortcuts = portal.Shortcuts(actions, bound, self.disconnect_keys)
            self.bind.set_label(tr("Disable global shortcuts"))
            self.shortcuts.start()
        except GLib.Error as exc:
            self.disconnect_keys(exc.message)

    def disconnect_keys(self, error=None):
        if self.shortcuts:
            self.shortcuts.close()
        self.shortcuts = None
        self.key_text.set_text(error or tr("Global shortcuts inactive"))
        self.bind.set_label(tr("Enable global shortcuts"))

    def refresh(self, *_):
        self.generation += 1
        self.more.set_visible(False)
        while self.items.get_first_child():
            self.items.remove(self.items.get_first_child())
        try:
            files = library.entries(self.win.folder)
        except OSError as exc:
            self.summary.set_text(str(exc))
            return
        self.summary.set_text(tr("Recordings in this folder") + f" · {len(files)}")
        self.remaining = files
        self.more_files()

    def more_files(self, *_):
        generation = self.generation
        files, self.remaining = self.remaining[:30], self.remaining[30:]
        self.more.set_visible(bool(self.remaining))
        previews = []
        for path in files:
            row = Gtk.Box(spacing=6)
            image = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
            image.set_size_request(112, 64)
            row.append(image)
            name = Gtk.Label(label=path.name, ellipsize=Pango.EllipsizeMode.MIDDLE,
                             xalign=0, hexpand=True, max_width_chars=23)
            name.set_tooltip_text(str(path))
            row.append(name)
            if path.suffix == ".part":
                action = button("Recover copy", lambda btn, p=path: self.recover(btn, p))
                action.set_sensitive(self.win.state == "idle")
                row.append(action)
            else:
                row.append(button("Open", lambda _, p=path: self.win._launch(p)))
                previews.append((path, image))
            self.items.append(row)

        def show(image, data):
            if generation == self.generation:
                try:
                    loader = GdkPixbuf.PixbufLoader.new_with_type("png")
                    loader.write(data)
                    loader.close()
                    image.set_from_pixbuf(loader.get_pixbuf())
                    image.set_pixel_size(110)
                except GLib.Error:
                    pass

        def generate():
            for path, image in previews:
                if generation != self.generation or not self.get_visible():
                    break
                data = library.thumbnail(path)
                if data:
                    GLib.idle_add(show, image, data)
        Thread(target=generate, daemon=True).start()

    def recover(self, btn, path):
        if self.win.state != "idle":
            return
        btn.set_sensitive(False)
        self.summary.set_text(tr("Recovering a copy…"))

        def done(target, error):
            btn.set_sensitive(True)
            self.summary.set_text(error or tr("Recovered") + " · " + target.name)
            if target:
                self.win.last = target
                self.win.play.set_visible(True)
        async_result(lambda: library.recover(path), done)
