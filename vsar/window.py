from pathlib import Path
import signal
import sys
import time
from threading import Thread

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from . import compat, portal, preferences, webcam
from .camera_panel import CameraPanel
from .audio import audio_devices
from .devices import DeviceMenu
from .media import available_audio_profiles, available_profiles, Preview, Recording, check_space, missing_elements
from .portal import ScreenCast, Screenshot
from .screenshot import save_png
from .tray import Tray
from .i18n import tr
from .studio import Studio, async_result
from .library import Replay

FPS = (15, 30, 60)
DELAYS = (0, 3, 5)
SEGMENTS = (0, 300, 900, 1800, 3600)


def label(text, style=None, **kwargs):
    widget = Gtk.Label(label=text, **kwargs)
    if style:
        widget.add_css_class(style)
    return widget


def clock_text(seconds):
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"


class Window(Gtk.ApplicationWindow):
    def __init__(self, app, cast=None):
        super().__init__(application=app, title="VSAR", default_width=460)
        self.folder = compat.videos()
        if cast is None:
            cast, _ = portal.capabilities()
        self.modes = compat.video_modes(cast)
        self.cursor_modes = cast.get("AvailableCursorModes", 0)
        self.video_profiles = available_profiles()
        self.audio_profiles = available_audio_profiles()
        self.sound_problem = compat.audio_issue()
        if missing_elements("pipewiresrc"):
            self.modes = []
        self.camera_problem = webcam.issue() or compat.region_issue()
        if not self.camera_problem:
            self.modes.append("Webcam")
        self.modes.append("None")
        self.portal = self.recording = self.last = None
        self.closing = self.updating = False
        self.shot = self.last_png = None
        self.preview = self.picker = self.region = None
        self.state = "idle"
        self.timer = None
        self.warning = None
        self.connect("close-request", self._close)
        self.board = self.overlay = None
        self.exporting = False
        self._layout()
        self.tray = None
        self.studio = Studio(self)
        self._mode_changed()
        self._restore_preferences()
        self._idle()
        self.tray = Tray(self)
        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", self.quit)
        self.add_action(quit_action)
        app.set_accels_for_action("win.quit", ["<Control>q"])
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, self.quit)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, self.quit)

    def _restore_preferences(self):
        data = preferences.read()
        if not data:
            return
        destination = data.get("folder")
        if isinstance(destination, str):
            folder = Path(destination)
            try:
                if folder.is_absolute() and folder.is_dir():
                    self.folder = folder
                    self._show_folder()
            except OSError:
                pass
        for key, widget, options in (("fps", self.fps, FPS), ("delay", self.delay, DELAYS),
                                     ("split", self.split, SEGMENTS)):
            if data.get(key) in options:
                widget.set_selected(options.index(data[key]))
        for key, menu in (("output", self.output), ("mic", self.mic)):
            menu.restore(data.get(key), data.get(key + "_label"))
        if not self.sound_problem and data.get("system") in (0, 1):
            self.system.set_active(bool(data["system"]))

        # Never silently change a missing window or camera into full-screen capture.
        mode = data.get("video")
        camera = data.get("camera")
        if camera in self.panel.devices and self.panel.devices[camera] == data.get("camera_name"):
            self.panel.selector.set_selected(list(self.panel.devices).index(camera))
        elif mode == "Webcam":
            mode = "None"
        if mode:
            self.video.set_selected(self.modes.index(mode if mode in self.modes else "None"))
        for audio, profiles in ((False, self.video_profiles), (True, self.audio_profiles)):
            title = data.get("audio_format" if audio else "video_format")
            titles = [p.title for p in profiles]
            if title in titles:
                self.saved_format[audio] = titles.index(title)
            elif isinstance(title, str) and title.startswith("MP4 · H.264"):
                self.saved_format[audio] = next(
                    (i for i, p in enumerate(profiles) if p.encoder == "libx264"), 0)
        self.format.set_selected(self.saved_format[self.audio_only])

    def _save_preferences(self):
        data = {"folder": str(self.folder), "fps": self.frame_rate,
                "delay": DELAYS[self.delay.get_selected()], "split": SEGMENTS[self.split.get_selected()],
                "video": self.modes[self.video.get_selected()],
                "system": int(self.system.get_active()),
                "camera": self.panel.selected, "camera_name": self.panel.devices.get(self.panel.selected)}
        for key, menu in (("output", self.output), ("mic", self.mic)):
            data[key] = menu.selected
            data[key + "_label"] = menu.description
        for audio, profiles in ((False, self.video_profiles), (True, self.audio_profiles)):
            idx = self.format.get_selected() if audio == self.audio_only else self.saved_format[audio]
            if idx < len(profiles):
                data["audio_format" if audio else "video_format"] = profiles[idx].title
        try:
            data.update(self.studio.values())
            preferences.write(data)
        except OSError as exc:
            print(f"VSAR could not save preferences: {exc}", file=sys.stderr)

    def _layout(self):
        bar = Gtk.HeaderBar()
        bar.set_title_widget(Gtk.Box())
        brand = Gtk.Box(spacing=8)
        logo = Gtk.Image.new_from_icon_name("media-record-symbolic")
        logo.add_css_class("logo")
        brand.append(logo)
        brand.append(label("VSAR", "brand"))
        bar.pack_start(brand)
        self.open_folder = Gtk.Button(icon_name="folder-open-symbolic",
                                      tooltip_text=tr("Open output folder"))
        self.open_folder.add_css_class("flat")
        self.open_folder.connect("clicked", self._open_folder)
        bar.pack_end(self.open_folder)
        self.studio_btn = studio = Gtk.Button(label=tr("Studio"), tooltip_text=tr("Settings and history"))
        studio.connect("clicked", lambda *_: self.studio.present())
        bar.pack_end(studio)
        self.draw_btn = Gtk.Button(icon_name="document-edit-symbolic", visible=False,
                                   tooltip_text=tr("Presentation"))
        self.draw_btn.connect("clicked", lambda *_: self.board.present())
        bar.pack_end(self.draw_btn)
        self.replay_btn = Gtk.Button(icon_name="document-save-symbolic", visible=False,
                                     tooltip_text=tr("Save replay") + " (Ctrl+B)")
        self.replay_btn.connect("clicked", self.export_replay)
        bar.pack_end(self.replay_btn)
        for key, name, callback in (("b", "replay", self.export_replay),
                                    ("m", "mute", self.toggle_mic),
                                    ("r", "record", self._toggle)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            self.add_action(action)
            self.get_application().set_accels_for_action("win." + name, ["<Control>" + key])
        self.check_button = Gtk.Button(icon_name="dialog-information-symbolic",
                                       tooltip_text=tr("Check available resources"))
        self.check_button.add_css_class("flat")
        self.check_button.connect("clicked", self._check)
        bar.pack_end(self.check_button)
        self.set_titlebar(bar)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        body.add_css_class("body")
        self.set_child(body)
        status = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        self.clock = label(clock_text(0), "timer")
        self.info = label("", "status", wrap=True, justify=Gtk.Justification.CENTER,
                          max_width_chars=44, wrap_mode=Pango.WrapMode.WORD_CHAR)
        status.append(self.clock)
        status.append(self.info)
        self.meters = Gtk.Box(spacing=16, homogeneous=True, visible=False)
        self.bars = []
        for title in (tr("System audio"), tr("Microphone")):
            group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            bar = Gtk.ProgressBar()
            bar.update_property([Gtk.AccessibleProperty.LABEL], [title + " peak"])
            group.append(label(title, "meter-title", xalign=0))
            group.append(bar)
            self.meters.append(group)
            self.bars.append(bar)
        status.append(self.meters)
        body.append(status)

        self.settings = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.settings.add_css_class("settings")
        settings_scroll = Gtk.ScrolledWindow(child=self.settings,
            hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=155,
            propagate_natural_height=True)
        body.append(settings_scroll)
        self.video = Gtk.DropDown.new_from_strings([tr(k) for k in self.modes] or [tr("Unavailable")])
        self.video.set_tooltip_text(tr("Choose a video source or None for audio only."))
        self.fps = Gtk.DropDown.new_from_strings([f"{n} fps" for n in FPS])
        self.fps.set_selected(1)
        video = Gtk.Box(spacing=6)
        video.append(self.video)
        video.append(self.fps)
        self._row("video-display-symbolic", "Video", video)
        self.profiles = None
        self.saved_format = {True: 0, False: 0}
        self.format = Gtk.DropDown()
        self._row("video-x-generic-symbolic", "Format", self.format)
        self.cam_switch = Gtk.Switch(valign=Gtk.Align.CENTER, tooltip_text=tr("Record picture-in-picture"))
        self.cam_switch.update_property([Gtk.AccessibleProperty.LABEL], [tr("Webcam overlay")])
        self.cam_button = Gtk.Button()
        self.cam_button.add_css_class("flat")
        self.cam_label = label("", "linktext", max_width_chars=16, ellipsize=Pango.EllipsizeMode.END)
        self.cam_button.set_child(self.cam_label)
        controls = Gtk.Box(spacing=10)
        controls.append(self.cam_button)
        controls.append(self.cam_switch)
        self.camera_row = self._row("camera-web-symbolic", tr("Webcam"), controls)
        self.panel = CameraPanel(self)
        self.cam_button.connect("clicked", lambda *_: self.panel.present())
        self.video.connect("notify::selected", self._mode_changed)
        self.cam_switch.connect("notify::active", self._mode_changed)
        self.system = Gtk.Switch(active=not self.sound_problem)
        self.output = self._audio_row("audio-volume-high-symbolic", tr("System audio"),
                                      "sink", self.system)
        self.microphone = Gtk.Switch()
        self.mic = self._audio_row("audio-input-microphone-symbolic", tr("Microphone"),
                                   "source", self.microphone)
        self.system.connect("notify::active", self._mode_changed)
        self.microphone.connect("notify::active", self._mode_changed)
        self.delay = Gtk.DropDown.new_from_strings([tr("None"), "3 sec", "5 sec"])
        self.delay.set_selected(1)
        self.countdown_row = self._row("alarm-symbolic", tr("Countdown"), self.delay)
        self.split = Gtk.DropDown.new_from_strings(
            [tr("Single file"), "5 min", "15 min", "30 min", "60 min"])
        self.split.set_tooltip_text(tr("Approximate length of each part. Recording continues between files."))
        self._row("folder-symbolic", tr("Auto split"), self.split)
        self.destination = Gtk.Button()
        self.destination.add_css_class("flat")
        self.folder_label = label("", "linktext", max_width_chars=19,
                                  ellipsize=Pango.EllipsizeMode.START)
        self.destination.set_child(self.folder_label)
        self.destination.connect("clicked", self._select_folder)
        self._row("folder-videos-symbolic", tr("Save to"), self.destination)
        self._show_folder()

        self.action = Gtk.Button()
        self.action.add_css_class("action")
        self.action.connect("clicked", self._toggle)
        actions = Gtk.Box(spacing=10)
        self.action.set_hexpand(True)
        self.pause = Gtk.Button(label=tr("Pause"), visible=False, tooltip_text=tr("Pause or resume (Ctrl+P)"))
        self.pause.add_css_class("pause")
        self.pause.connect("clicked", self._pause)
        actions.append(self.pause)
        actions.append(self.action)
        toggle = Gio.SimpleAction.new("pause", None)
        toggle.connect("activate", self._pause)
        self.add_action(toggle)
        self.get_application().set_accels_for_action("win.pause", ["<Control>p"])
        self.photo = Gtk.Button(tooltip_text=tr("Take a screenshot (Ctrl+S)"))
        self.photo.add_css_class("photo")
        photo_content = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        photo_content.append(Gtk.Image.new_from_icon_name("camera-photo-symbolic"))
        photo_content.append(label(tr("Screenshot")))
        self.photo.set_child(photo_content)
        self.photo.connect("clicked", self._take_photo)
        actions.append(self.photo)
        body.append(actions)
        shortcut = Gio.SimpleAction.new("screenshot", None)
        shortcut.connect("activate", self._take_photo)
        self.add_action(shortcut)
        self.get_application().set_accels_for_action("win.screenshot", ["<Control>s"])
        self.photo_info = label("", "status", visible=False, max_width_chars=44,
                                wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR)
        body.append(self.photo_info)
        self.view_png = Gtk.Button(label=tr("Open screenshot"), visible=False)
        self.view_png.add_css_class("flat")
        self.view_png.connect("clicked", lambda *_: self._launch(self.last_png))
        body.append(self.view_png)
        self.play = Gtk.Button(label=tr("Open last recording"), visible=False)
        self.play.add_css_class("flat")
        self.play.connect("clicked", lambda *_: self._launch(self.last))
        body.append(self.play)

    def _check(self, *_):
        dialog = Gtk.Window(title=tr("Compatibility · VSAR"), transient_for=self,
                            default_width=580, default_height=550, destroy_with_parent=True)
        text = label(tr("Checking resources…"), selectable=True, wrap=True,
                     wrap_mode=Pango.WrapMode.WORD_CHAR, xalign=0, yalign=0)
        text.add_css_class("report")
        dialog.set_child(Gtk.ScrolledWindow(child=text, hscrollbar_policy=Gtk.PolicyType.NEVER))
        dialog.present()
        folder = self.folder
        display = type(self.get_display()).__name__

        def scan():
            result = compat.format_report(compat.report(folder, display))
            GLib.idle_add(text.set_text, result)

        Thread(target=scan, daemon=True).start()

    def _audio_row(self, icon, title, kind, switch):
        group = Gtk.Box(spacing=12)
        menu = DeviceMenu(kind, switch)
        group.append(menu)
        switch.set_valign(Gtk.Align.CENTER)
        switch.update_property([Gtk.AccessibleProperty.LABEL], [title])
        group.append(switch)
        if self.sound_problem:
            group.set_sensitive(False)
            group.set_tooltip_text(self.sound_problem)
        self._row(icon, title, group)
        return menu

    def _row(self, icon, title, control):
        row = Gtk.Box(spacing=12)
        row.add_css_class("row")
        row.append(Gtk.Image.new_from_icon_name(icon))
        row.append(label(title, xalign=0, hexpand=True))
        control.set_valign(Gtk.Align.CENTER)
        control.update_property([Gtk.AccessibleProperty.LABEL], [title])
        row.append(control)
        self.settings.append(row)
        return row

    @property
    def frame_rate(self):
        return FPS[self.fps.get_selected()]

    @property
    def audio_only(self):
        return self.modes[self.video.get_selected()] == "None"

    @property
    def camera_only(self):
        return self.modes[self.video.get_selected()] == "Webcam"

    @property
    def uses_camera(self):
        return not self.audio_only and (self.camera_only or self.cam_switch.get_active())

    @property
    def has_audio(self):
        return self.system.get_active() or self.microphone.get_active()

    def _mode_changed(self, *_):
        if self.audio_only:
            self.panel.set_visible(False)
            self.cam_switch.set_active(False)
        self.fps.set_visible(not self.audio_only)
        self.camera_row.set_visible(not self.audio_only)
        profiles = self.audio_profiles if self.audio_only else self.video_profiles
        if profiles is not self.profiles:
            if self.profiles:
                self.saved_format[not self.audio_only] = self.format.get_selected()
            self.profiles = profiles
            self.format.set_model(Gtk.StringList.new([p.title for p in profiles] or [tr("Unavailable")]))
            self.format.set_selected(self.saved_format[self.audio_only])
            self.format.set_tooltip_text(
                tr("WebM Opus uses about 0.72 MB/min. MKA FLAC preserves the mixed audio losslessly.")
                if self.audio_only else
                tr("Compact WebM VP9 uses about 13 MB/min at the target bitrate with audio. "
                "Choose MP4 with H.264 and AAC for compatibility."))
        if self.state == "idle":
            self.info.set_text(self._prompt())
            self._sensitivity()

    def _prompt(self):
        if self.audio_only and not self.has_audio:
            return tr("All sources are off. Select video or audio to record.")
        if not self.profiles:
            return tr("No recording format available. Check compatibility for details.")
        if self.audio_only:
            return tr("Audio only · No screen or webcam capture")
        if self.uses_camera and not self.panel.selected:
            return tr("No camera detected. Open Webcam to refresh.")
        if self.camera_only:
            return tr("Webcam only · No screen capture")
        if self.uses_camera:
            return tr("Webcam overlay on · Click the camera name to position it.")
        if not self.has_audio:
            return tr("Video only · No audio capture")
        return tr("Choose a source when you start recording.")

    def _show_folder(self):
        self.folder_label.set_text(self.folder.name or "/")
        self.destination.set_tooltip_text(str(self.folder))

    def _select_folder(self, *_):
        if not hasattr(Gtk, "FileDialog"):
            chooser = Gtk.FileChooserNative.new(
                tr("Choose output folder"), self, Gtk.FileChooserAction.SELECT_FOLDER,
                tr("Choose"), tr("Cancel"))
            if self.folder.is_dir():
                chooser.set_current_folder(Gio.File.new_for_path(str(self.folder)))

            def response(dialog, result):
                if result == Gtk.ResponseType.ACCEPT:
                    self._folder_chosen(dialog.get_file())
                dialog.destroy()
                self.chooser = None

            self.chooser = chooser
            chooser.connect("response", response)
            chooser.show()
            return
        chooser = Gtk.FileDialog(title=tr("Choose output folder"))
        if self.folder.is_dir():
            chooser.set_initial_folder(Gio.File.new_for_path(str(self.folder)))

        def selected(dialog, result):
            try:
                self._folder_chosen(dialog.select_folder_finish(result))
            except GLib.Error as exc:
                if not exc.matches(Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED):
                    self.info.set_text(exc.message)

        chooser.select_folder(self, None, selected)

    def _folder_chosen(self, file):
        path = file.get_path() if file else None
        if not path:
            self.info.set_text(tr("Choose a local folder."))
            return
        self.folder = Path(path)
        self._show_folder()

    def _launch(self, path):
        def opened(obj, result):
            try:
                Gio.AppInfo.launch_default_for_uri_finish(result)
            except GLib.Error as exc:
                self.info.set_text(exc.message)
        Gio.AppInfo.launch_default_for_uri_async(path.as_uri(), None, None, opened)

    def _open_folder(self, *_):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            self._launch(self.folder)
        except OSError as exc:
            self.info.set_text(str(exc))

    def _sensitivity(self):
        idle = self.state == "idle"
        for row in self.settings:
            row.set_sensitive(idle and not self.shot)
        self.camera_row.set_sensitive(not self.camera_problem and (
            (idle and not self.shot) or (self.state == "recording" and self.uses_camera)))
        self.cam_switch.set_sensitive(idle)
        self.cam_switch.set_visible(not self.camera_only)
        self.camera_row.set_tooltip_text(self.camera_problem)
        self.panel.sync()
        can_start = bool(self.profiles and not self.shot and (not self.audio_only or self.has_audio))
        self.action.set_sensitive(not self.updating and (can_start if idle else self.state != "saving"))
        self.photo.set_sensitive(not self.updating and self.state in ("idle", "recording", "paused") and not self.shot)

        if self.tray:
            self.tray.update()

    def _take_photo(self, *_):
        if not self.photo.get_sensitive() or self.closing:
            return
        try:
            check_space(self.folder)
            self.shot = Screenshot(self._photo_ready, self._photo_done)
            self.photo_info.set_text(tr("Choose what to capture in the system dialog."))
            self.photo_info.set_visible(True)
            self._sensitivity()
            self.shot.start()
        except (OSError, RuntimeError, GLib.Error) as exc:
            self._photo_done(str(exc))

    def _photo_ready(self, uri):
        self.photo_info.set_text(tr("Saving screenshot…"))
        folder = self.folder

        def write():
            try:
                path = save_png(uri, folder)
            except (GLib.Error, OSError, ValueError) as exc:
                GLib.idle_add(self._photo_done, str(exc))
            else:
                GLib.idle_add(self._photo_done, None, path)

        Thread(target=write).start()

    def _photo_done(self, error=None, path=None):
        if self.shot:
            self.shot.close()
            self.shot = None
        if self.closing:
            return
        self._sensitivity()
        self.photo_info.set_visible(bool(error))
        self.photo_info.set_text(error or "")
        if path:
            self.last_png = path
            self.view_png.set_tooltip_text(str(path))
            self.view_png.set_label(tr("Open screenshot") + time.strftime(" · %H:%M:%S"))
            self.view_png.set_visible(True)

    def _set(self, state, message, button):
        self.state = state
        self.info.set_text(tr(message))
        self.action.set_label(tr(button))
        active = state in ("recording", "paused")
        self.countdown_row.set_visible(not active)
        self.pause.set_visible(active)
        self.draw_btn.set_visible(active and self.board is not None)
        self.replay_btn.set_visible(active and isinstance(self.recording.output, Replay))
        self.studio.sync()
        self.pause.set_label(tr("Resume") if state == "paused" else tr("Pause"))
        self.meters.set_visible(active and self.has_audio and not missing_elements("level"))
        if state != "recording":
            for bar in self.bars:
                bar.set_fraction(0)
                bar.remove_css_class("hot")
                bar.set_tooltip_text(None)
        self._sensitivity()
        self.play.set_visible(state == "idle" and self.last is not None)
        if state == "recording":
            self.clock.add_css_class("active")
        else:
            self.clock.remove_css_class("active")

    def _idle(self, message=None):
        self._cancel_timer()
        if self.preview:
            self.preview.close()
            self.preview = None
        if self.picker:
            self.picker.destroy()
            self.picker = None
        self.region = None
        if self.portal:
            self.portal.close()
            self.portal = None
        if self.board:
            self.board.finish()
        self.board = self.overlay = None
        self.recording = None
        self.clock.set_text(clock_text(0))
        self._set("idle", message or self._prompt(), tr("Start recording"))
        if self.closing:
            self.panel.set_visible(False)
            self.tray.close()
            self.destroy()
        elif message and not self.get_visible():
            self.present()

    def schedule(self, moment):
        if self.state != "idle" or not self.action.get_sensitive():
            self.info.set_text(tr("Select recording sources first."))
            return
        target = moment.timestamp()
        self._set("scheduled", tr("Scheduled") + " · " + moment.strftime("%Y-%m-%d %H:%M"), tr("Cancel"))

        def fire():
            if time.time() < target:
                return True
            self.timer = None
            self._idle()
            self.present()
            if time.time() - target < 60:
                self._toggle()
            else:
                self.info.set_text(tr("Scheduled time missed"))
            return False
        self.timer = GLib.timeout_add(500, fire)

    def toggle_mic(self, *_):
        if self.microphone.get_active():
            mute = self.studio.mutes[1]
            mute.set_active(not mute.get_active())

    def export_replay(self, *_):
        if self.state not in ("recording", "paused") or self.exporting:
            return
        output = self.recording.output
        if not isinstance(output, Replay):
            return
        try:
            save = output.snapshot()
        except (RuntimeError, OSError) as exc:
            self.info.set_text(tr(str(exc)))
            return
        self.exporting = True
        self.replay_btn.set_sensitive(False)
        application = self.get_application()
        application.hold()

        def done(target, error):
            self.exporting = False
            if not self.closing:
                self.replay_btn.set_sensitive(True)
                self.photo_info.set_text(error or tr("Replay saved") + " · " + target.name)
                self.photo_info.set_visible(True)
            application.release()
        async_result(save, done)

    def _toggle(self, *_):
        if self.closing or not self.action.get_sensitive():
            return
        if self.state == "idle":
            self.warning = None
            self._save_preferences()
            try:
                if self.studio.replay_seconds and (self.split.get_selected() or
                        self.profiles[self.format.get_selected()].extension != "webm"):
                    raise RuntimeError(tr("Replay needs WebM and Single file."))
                check_space(self.folder)
                mode = self.modes[self.video.get_selected()]
                if self.uses_camera:
                    self._camera_device()
                if self.camera_only or self.audio_only:
                    self._ready()
                    return
                message = {"Screen": tr("Choose a display."), "Window": tr("Choose a window."),
                           "Area": tr("Choose a display to select an area.")}
                self._set("selecting", message[mode], tr("Cancel"))
                self.portal = ScreenCast(self._ready, self._idle, self._stop)
                self.portal.start(2 if mode == "Window" else 1, self.cursor_modes)
            except (OSError, RuntimeError, GLib.Error) as exc:
                self._idle(str(exc))
        else:
            self._stop()

    def _camera_device(self):
        path = self.panel.selected
        if not path or webcam.devices().get(path) != self.panel.devices[path]:
            raise RuntimeError(tr("Camera unavailable. Open Webcam to refresh and choose a device."))
        return path

    def _ready(self, *remote):
        if self.modes[self.video.get_selected()] == "Area" and not self.region:
            self._set("preview", tr("Preparing preview…"), tr("Cancel"))
            self.preview = Preview(remote, self._pick_region, self._idle)
            self.timer = GLib.timeout_add(10000, self._timeout)
            self.preview.start()
            return
        self.remote = remote
        self.remaining = DELAYS[self.delay.get_selected()]
        if self._countdown():
            self.timer = GLib.timeout_add(1000, self._countdown)

    def _pick_region(self, image):
        from .region import RegionPicker
        self._cancel_timer()
        self.preview.close()
        self.preview = None
        self._set("region", tr("Drag to select an area."), tr("Cancel"))
        self.picker = RegionPicker(self, image, self._selected_region, self._stop)
        self.picker.present()

    def _selected_region(self, region):
        self.region = region
        self.picker.destroy()
        self.picker = None
        self._set("selecting", tr("Area selected."), tr("Cancel"))
        self.portal.open_remote()

    def _countdown(self):
        if self.remaining:
            self._set("countdown", tr("Recording starts in {n} s").format(n=self.remaining), tr("Cancel"))
            self.remaining -= 1
            return True
        self.timer = None
        self._set("starting", tr("Starting recording…"), tr("Cancel"))
        try:
            self.devices = audio_devices(self.system.get_active(), self.microphone.get_active(),
                                         self.output.selected, self.mic.selected)
            studio = self.studio
            draw = studio.drawing.get_active() or studio.pointer.get_active()
            if not self.audio_only and (draw or studio.logo):
                from .presenter import Overlay
                self.overlay = Overlay(studio.logo, draw, studio.pointer.get_active())
            self.recording = Recording(self.folder, self.frame_rate,
                                       self.devices, self.remote, self._started, self._finished,
                                       self.region, self.profiles[self.format.get_selected()],
                                       SEGMENTS[self.split.get_selected()],
                                       self._camera_device() if self.uses_camera else None,
                                       self.panel.layout if self.uses_camera and not self.camera_only else None,
                                       resolution=self.panel.resolution if self.uses_camera else None,
                                       fixed_rate=self.uses_camera and self.panel.fixed.get_active(),
                                       on_level=self._level, separate=studio.separate.get_active(),
                                       bitrate=studio.bitrate, overlay=self.overlay,
                                       replay=studio.replay_seconds)
            for i in range(2):
                studio.volume_changed(None, i)
            self.timer = GLib.timeout_add(12000, self._timeout)
            self.recording.start()
        except (OSError, RuntimeError, ValueError, ImportError, GLib.Error) as exc:
            self._idle(str(exc))
        return False

    def _started(self):
        self._cancel_timer()
        self.active_bars = []
        for switch, bar in zip((self.system, self.microphone), self.bars):
            bar.get_parent().set_visible(switch.get_active())
            if switch.get_active():
                self.active_bars.append(bar)
        if self.overlay and self.overlay.enabled:
            from .presenter import Board
            self.board = Board(self, self.overlay)
        self._set("recording", tr("Recording"), tr("Stop and save"))
        if self.studio.minimize.get_active() and not self.board:
            self.studio.set_visible(False)
            self.minimize()
        if self.board:
            self.board.present()
        # Live sources may already have recorded frames when GTK receives PLAYING.
        self.begin = time.monotonic() - self.recording.elapsed()
        self.timer = GLib.timeout_add(500, self._tick)

    def _level(self, index, peak):
        if self.state != "recording":
            return
        bar = self.active_bars[index]
        bar.set_fraction(min(1, max(0, (peak + 60) / 60)))
        bar.set_tooltip_text(f"{peak:.1f} dBFS" if peak > -60 else tr("Below −60 dBFS"))
        if peak >= -1:
            bar.add_css_class("hot")
        else:
            bar.remove_css_class("hot")

    def _pause(self, *_):
        if self.state not in ("recording", "paused") or self.closing:
            return
        paused = self.state == "recording"
        if not self.recording.set_paused(paused):
            return
        now = time.monotonic()
        if paused:
            self.paused_at = now
            self.clock.set_text(clock_text(int(now - self.begin)))
            self._set("paused", tr("Paused · Sources remain connected"), tr("Stop and save"))
        else:
            self.begin += now - self.paused_at
            self._set("recording", tr("Recording"), tr("Stop and save"))

    def _tick(self):
        try:
            free = check_space(self.folder)
        except (OSError, RuntimeError):
            self.warning = tr("Stopped automatically because disk space is low.")
            self.timer = None
            self._stop()
            return False
        if self.state == "paused":
            return True
        elapsed = time.monotonic() - self.begin
        self.clock.set_text(clock_text(int(elapsed)))
        limit = self.studio.duration.get_value_as_int() * 60
        if limit and elapsed >= limit:
            self.timer = None
            self._stop()
            return False
        try:
            size, current = self.recording.progress()
            status = tr("Part {n}").format(n=current) if self.recording.output.seconds else tr("Recording")
            stats = self.recording.input_rate
            if stats and stats.rate is not None:
                status += " · " + tr("Camera {rate:.1f} fps").format(rate=stats.rate)
                if stats.gaps:
                    status += " · " + tr("{n} missed").format(n=stats.gaps)
            if self.microphone.get_active() and self.studio.mutes[1].get_active():
                status += " · " + tr("Mic muted")
            detail = GLib.format_size(size)
            if isinstance(self.recording.output, Replay):
                detail = tr("Replay") + f" · {self.recording.output.length} s"
            elif elapsed >= 5 and size > 65536:
                left = int(free * elapsed / size)
                detail += " · " + tr("about {time} left").format(time=clock_text(left))
            self.info.set_text(f"{status} · {detail}")
        except OSError:
            self.warning = tr("The recording file is no longer accessible.")
            self.timer = None
            self._stop()
            return False
        return True

    def _cancel_timer(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None

    def _timeout(self):
        self.timer = None
        if self.preview:
            self._idle(tr("The display did not send a frame."))
        else:
            self.recording.finish(tr("Recording timed out. Check your sources."))
        return False

    def _stop(self):
        if self.state == "saving":
            return
        if not self.recording:
            self._idle(tr("Recording cancelled."))
            return
        self._cancel_timer()
        self._set("saving", tr("Saving recording…"), tr("Saving…"))
        self.timer = GLib.timeout_add(10000, self._timeout)
        self.recording.stop()

    def _finished(self, path, error):
        self._cancel_timer()
        output = self.recording.output
        if isinstance(output, Replay) and path:
            self._set("saving", tr("Saving replay…"), tr("Saving…"))
            try:
                save = output.snapshot()
            except (OSError, RuntimeError) as exc:
                self._idle(str(exc))
                return

            def done(result, problem):
                if result:
                    try:
                        output.discard_saved()
                    except OSError:
                        self.warning = tr("Replay saved. Some temporary clips remain.")
                else:
                    problem = f"{problem} · {path}"
                self._saved(result, problem)
            async_result(save, done)
        else:
            self._saved(path, error)

    def _saved(self, path, error):
        if path:
            self.last = path
            if path.is_dir():
                self.play.set_label(tr("Open recording folder"))
                message = tr("{n} parts saved in {name}").format(n=self.recording.output.count, name=path.name)
            else:
                self.play.set_label(tr("Open last recording"))
                message = tr("Saved to {name}").format(name=path.parent.name) + " · " + path.name
            message = self.warning or message
            stats = self.recording.input_rate
            if stats and stats.gaps:
                message += " · " + tr("{n} camera frames missed. Try a lower resolution.").format(n=stats.gaps)
        else:
            message = error
        if self.recording.restore_failed:
            message = (message or "") + " · Could not restore the camera frame rate setting."
        self._idle(message)

    def quit(self, *_):
        if self.updating:
            self.studio.present()
            return
        self.closing = True
        if not self._close():
            self.destroy()

    def _close(self, *_):
        if self.updating:
            self.studio.present()
            return True
        self._save_preferences()
        if self.tray.available and not self.closing:
            self.studio.set_visible(False)
            self.panel.set_visible(False)
            self.set_visible(False)
            return True
        self.closing = True
        self.studio.disconnect_keys()
        if self.shot:
            self.shot.close()
            self.shot = None
        if self.state == "idle":
            self.panel.set_visible(False)
            self.tray.close()
            return False
        self._stop()
        return True


def load_styles():
    css = Gtk.CssProvider()
    css.load_from_path(str(Path(__file__).with_name("style.css")))
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def main():
    GLib.set_application_name("VSAR")
    app = Gtk.Application(application_id="io.github.gabriel_moisa.vsar")

    def activate(application):
        window = application.get_active_window()
        if not window:
            load_styles()
            window = Window(application)
        window.present()

    app.connect("activate", activate)
    return app.run(sys.argv)
