# VSAR — Video Screen and Audio Recorder for Linux

Record a monitor, window, selected area, webcam or audio alone. Add a movable camera overlay, mix microphone and system audio, and take PNG screenshots while recording. VSAR is a free GTK 4 desktop application for Linux, with Ubuntu GNOME as its primary target. Captures stay on your computer.

[Download VSAR](https://github.com/gabriel-moisa/vsar/releases) · [Ghid în română](README.ro.md) · [Ubuntu packaging](docs/ubuntu.md) · [MIT license](LICENSE)

![VSAR with compact WebM selected, system audio on and webcam and microphone off](docs/vsar.png)

## Install from a release

Starting with 0.4.1, releases include a standalone installer. Check that [the release](https://github.com/gabriel-moisa/vsar/releases/latest) has an `install-vsar.sh` asset. On Ubuntu, Debian, CachyOS, Arch Linux, Fedora or openSUSE run the following command as a regular user in a new directory.

```sh
curl -fLSs https://github.com/gabriel-moisa/vsar/releases/latest/download/install-vsar.sh -o install-vsar.sh && sh install-vsar.sh
```

If curl is missing on Ubuntu, run `sudo apt update && sudo apt install curl` first. The installer detects the distribution, downloads the matching package, checks its SHA-256 against the value in the installer and invokes the package manager. Only installation needs administrator privileges. To review the script first, run the download step on its own.

Use `sh install-vsar.sh --download-only` to save a package, `--verify-only` to check a download or `--flatpak` for the x86-64 Flatpak. To transfer an installer between computers, copy the script and the matching package together, then use `sh install-vsar.sh --local`. Dependencies may still require an internet connection. If you have the full set of release files, see [release verification and packaging](docs/releases.md).

For an offline Flatpak install, transfer the installer and the x86-64 bundle together. Run `sh install-vsar.sh --local --flatpak` in a terminal. The installer uses an existing GNOME 50 runtime. If the runtime is missing, allow Flatpak to download it.

Launch VSAR from the applications menu or run `vsar`. Check the installed version and capture capabilities with `vsar --version` and `vsar --check`.

## Install VSAR 0.4.1 locally

The current checkout builds installable packages. Public releases can lag behind this checkout. From a prepared checkout, run `./install.sh` as a regular user. It selects a matching package in `dist/` or builds one if it is missing. Launch **VSAR** from the desktop applications menu or run `vsar` from any directory. Check the installed version with `vsar --version`. Only the package manager needs administrator privileges.

For a new local build after editing code, rebuild the package first. Each package includes the application, icon, desktop launcher and manual. Local packages are unsigned.

## Install on CachyOS or Arch Linux

From a current checkout, run these commands as a regular user on an up-to-date system.

```sh
sudo pacman -S --needed base-devel
./install.sh
vsar --check
vsar
```

The installer uses a local Arch package or builds one with makepkg. To install a downloaded package directly, use `sudo pacman -U ./vsar-0.4.1-1-any.pkg.tar.zst`. Pacman asks for authorization to install dependencies and VSAR. To build without installing VSAR, run `./build-arch.sh`. To remove it, run `sudo pacman -R vsar`. The Ubuntu release installer contains only a Debian package.

Use the portal backend for your desktop. Plasma uses `xdg-desktop-portal-kde`, GNOME uses `xdg-desktop-portal-gnome`, Hyprland uses `xdg-desktop-portal-hyprland` and Sway uses `xdg-desktop-portal-wlr`. Window capture depends on the backend. Audio needs a running PulseAudio server or `pipewire-pulse`. Optional packages include `ffmpeg` for H.264 and `v4l-utils` for camera controls.

The [CachyOS test](docs/testing.md) used KDE Plasma on Wayland in an isolated live VM. The Arch package was also tested in a separate Arch environment.

## Install on Ubuntu

For a local build run these commands in the project directory. When installing a downloaded [release](https://github.com/gabriel-moisa/vsar/releases), use the filename and path of that release.

```sh
sudo apt install ./dist/vsar_0.4.1-1_all.deb
vsar --check
vsar
```

Alternatively, download and extract `vsar-0.4.1-installer.tar.gz`, enter the extracted folder and run `./install.sh`. The script uses APT to install the included package and resolve dependencies. Only installation needs administrator privileges.

Launch **VSAR** from the applications menu or a terminal. To uninstall, run `sudo apt remove vsar`. Recordings and screenshots are kept. This project build is unsigned and distributed independently of the official Ubuntu archive. It adds no repositories or background services.

## Fedora, openSUSE and Flatpak

For an RPM, use `sudo dnf install ./dist/rpm/fedora/vsar-0.4.1-1.fedora.noarch.rpm` or `sudo zypper install ./dist/rpm/opensuse/vsar-0.4.1-1.opensuse.noarch.rpm`. To build with rpmbuild, use `./build-rpm.sh fedora` or `./build-rpm.sh opensuse`. For a signed release, [verify the RPM key and package](docs/releases.md#rpm-signatures) first. Unattended Zypper updates need a trusted signing key. The [tests on Fedora and openSUSE](docs/testing.md) used virtual devices. Physical devices and full desktop sessions on those two distributions still need testing.

To install a bundle, run `flatpak install --user ./dist/flatpak/vsar-0.4.1-x86_64.flatpak`. Launch it from the menu or use `flatpak run io.github.gabriel_moisa.vsar`. To build locally, install the GNOME 50 runtime with `flatpak install --user flathub org.gnome.Platform//50` and run `./build-flatpak.sh`. Flatpak has access to Videos, the desktop portals, graphics, PulseAudio and the network for updates. Other folders use the file chooser. Direct webcam access and the tray may be unavailable in the sandbox. Prefer the native package for V4L2.

## Updates

In **Studio → Settings** choose **Check for updates** or run `vsar --check-update`. An optional startup check contacts GitHub at most once per day after a successful check. A new version adds an arrow to Studio. No background service runs. Checking never sends media or settings.

Choose **Install update…** while idle or run `vsar --update` and confirm. VSAR checks the latest stable release in this repository. It requires the expected filename for the platform, the size and the GitHub asset SHA-256 digest. The digest checks the download against GitHub metadata. It is not a separate publisher signature. With missing metadata, use the releases link and review the package manually. The system package manager handles native upgrades via polkit or sudo. The Flatpak build opens the verified bundle in the host software center. Quit VSAR completely and reopen it after upgrading. On older releases, install the new package once to get these controls.

## Studio

- **Capture** controls target bitrate, minimize on start, a local start date and time (`YYYY-MM-DD HH:MM`) and a stop limit in minutes of active recording. Keep VSAR running and the desktop awake. The portal may require confirmation at start. The free-space estimate uses the observed file size and leaves a 512 MiB reserve.
- **Replay** replaces continuous saving. Select WebM and Single file, then choose 30, 60 or 120 seconds. **Ctrl+B** exports recent complete segments. Stop also saves the last buffer. Boundaries follow keyframes, usually about two seconds apart. FFmpeg and ffprobe are required.
- **Audio** controls each recording input from 0 to 200% and allows live muting. **Ctrl+M** toggles the active microphone. With separate tracks, system audio is first and the microphone second. A player may play one track at a time.
- **Effects** adds a PNG logo and an interactive presentation preview. Draw, undo, clear, point or click in the preview. Keep the preview outside the recorded area. Pointer effects use only that panel. VSAR does not monitor global mouse events.
- **Settings** offers light, dark or system colors and English, Romanian or the system language. Restart to apply a new language. **Ctrl+R** starts or stops capture. Optional [global shortcuts](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.GlobalShortcuts.html) require the desktop's approval. The desktop can change the requested Ctrl+Shift+R, P, M and B combinations.
- **History** lists VSAR media in the selected folder and numbered session folders. Open a file in your default player. FFmpeg provides thumbnails and **Recover copy** for unfinished recordings. Recovery leaves the original .part intact. A truncated file without stream metadata can be unrecoverable.

## Recording controls

- **Pause / Resume** works in the main window (Ctrl+P) and tray. The timer and recording skip the pause. Devices and the portal session stay connected. Choose **Stop and save** to finish even while paused.
- **Audio meters** show the peak from each enabled input before mixing. The range is −60 to 0 dBFS. Red indicates a peak at or above −1 dBFS.
- **H.264 hardware encoding** is optional. In **Format**, look for VA-API, Intel QSV or NVENC. VSAR checks FFmpeg with three generated frames per candidate. This does not guarantee every resolution works. For software encoding select **MP4 · H.264 + AAC**.
- **Preferences** include source mode, frame rate, audio and video formats, countdown, split interval, destination and device selections. VSAR writes them to `$XDG_CONFIG_HOME/vsar/preferences.json` (normally `~/.config/vsar/preferences.json`) on start of recording and window close. The microphone and webcam overlay start off on each launch. Missing folders fall back to the default videos directory. Reselect any disconnected audio device.

## Choose what to record

Each source has a **None** option. The audio switches mirror the selections. Turning a switch back on restores the previous device.

| Goal | Video | System audio | Microphone |
| --- | --- | --- | --- |
| Video without sound | Screen, Window, Area or Webcam | None | None |
| Screen with narration | Screen, Window or Area | None | Default or a device |
| System sound only | None | Default or a device | None |
| Microphone only | None | None | Default or a device |
| Mixed audio only | None | Default or a device | Default or a device |
| Screenshots only | None | None | None |

With all sources set to **None**, **Start recording** is disabled both in the window and in the tray. Screenshots remain available.

For **audio only**, select **None** under Video. VSAR skips the screen sharing dialog and camera. Choose compact **WebM · Opus** at 96 kbit/s (about 0.72 MB/min at target rate) or **MKA · FLAC** for lossless compression of the mixed stereo signal. The countdown, output folder, tray controls and automatic splitting work in both modes.

## First recording

1. Choose **Screen**, **Window**, **Area** or **Webcam** under **Video**. Set 15, 30 or 60 fps. Start with **WebM · VP9 compact** at 30 fps for small files.
2. Select your audio sources and output folder. The default destination is the VSAR subfolder of your videos directory, usually `~/Videos/VSAR`.
3. Press **Start recording**. For desktop capture, choose one monitor or window in the system dialog. For **Area**, choose a monitor, then drag a rectangle on the preview. Press **Enter** to accept or **Esc** to cancel. VSAR needs access to the chosen display and writes only the selected rectangle to video.
4. Wait for the countdown and **REC**. Press **Stop and save** in the window or tray. Open the last recording or its folder from VSAR.

Use **Screenshot** or **Ctrl+S** with VSAR focused to save a PNG. The desktop screenshot dialog controls what you can select. It works independently of the video source. During recording, the dialog itself may appear in the video. VSAR keeps the original image returned by the desktop and saves a PNG copy.

### Webcam and picture-in-picture

- **Camera only** — Select **Webcam** under **Video**. Click the camera name to choose a device. No desktop sharing session is started.
- **Screen with camera** — Choose Screen, Window or Area and turn on the **Webcam** switch. Click the camera name, drag the blue tile to its position and use **Size** to adjust it. The default is 25% of the video width, near the bottom right.
- **While recording** — Click the camera name again to see the live camera preview. Drag or resize it in the layout window. The change is applied directly to the video. Close the layout window to keep recording. A full-screen capture can also include the controls, so keep them on another monitor or record a window.
- **Camera input** — Click the camera name before recording. With `v4l-utils` installed, VSAR queries the selected device and lists exact sizes for 15, 30 or 60 fps. Changing the rate can reset an unsupported size to **Auto**. Auto prefers 1280 × 720 and negotiates up to 1080p. Manual choices can include 4K. Try MP4 H.264 for high resolutions.
- **Fixed frame rate** — Off by default. Where supported, this temporarily prevents auto-exposure from slowing the camera. The image may darken. VSAR attempts to restore the previous setting when recording ends.
- **Camera status** — The displayed rate measures incoming camera frames. A missed-frame count indicates gaps in the sequence reported by the driver. Reduce resolution or improve lighting if the camera cannot keep up. Allow time for the first image before speaking.

Startup and device discovery read Linux device metadata. Opening camera settings can query the device without streaming images. Video capture begins when you start a recording with the camera enabled. If a device exposes multiple inputs, select the color camera.

### Audio

System audio is enabled by default when its software dependencies are available. The microphone starts off. Use the switches independently. **Default** resolves the device at recording time. Opening either device menu refreshes the list. Selecting a specific device enables that source.

The system audio source captures everything routed to the chosen output, including notifications. Both enabled sources are mixed into a single stereo track. Headphones help prevent microphone echo. Turn both off for a silent recording.

### Tray and shortcuts

| Indicator | State |
| --- | --- |
| Hollow ring | Idle |
| Amber bar | Selecting, counting down, starting or saving |
| Red disc | Recording. The menu shows **REC**. Some panels also display the text next to the icon. |

On desktops with a StatusNotifier host, **×** hides the window and recording continues. Use **Show VSAR** to restore it. The tray also offers recording controls, a screenshot command, the output folder and **Quit VSAR**. Press **Ctrl+Q** in the main window to save and exit.

If the tray host disappears, VSAR restores the hidden window. Without a tray, closing the window saves the recording and exits. On GNOME, check that the AppIndicators extension is enabled.

## Formats and storage

VSAR offers profiles supported by the installed plugins and codecs.

| Profile | Video | Audio when enabled | Best use |
| --- | --- | --- | --- |
| WebM · VP9 compact | VP9, target 1.6 Mbit/s | Opus 96 kbit/s | Small files, about 13 MB/min at target rate |
| WebM · VP8 | Adaptive VP8 | Opus 128 kbit/s | Lower CPU demand on some machines |
| MP4 · H.264 + AAC | H.264, 8-bit YUV 4:2:0 | AAC 128 kbit/s | Sharing with a wide range of players |
| MKV · VP8 | Adaptive VP8 | Opus 128 kbit/s | Matroska workflows |
| MP4 · H.264 · VA-API, Intel QSV or NVENC | Hardware H.264, target 4 Mbit/s | AAC 128 kbit/s | Offload encoding to a supported GPU |
| MP4 · VP9 | VP9, target 3.2 Mbit/s | Opus 128 kbit/s | Players supporting VP9 and Opus in MP4 |

Actual size varies with motion and content. H.264 uses the system FFmpeg with libx264 or a supported hardware encoder, passing frames through memory. Odd dimensions are padded by one pixel as needed. For slower computers, try 15 fps or a smaller area.

VSAR checks free space before starting and every half second while recording. Below 512 MiB it attempts to stop and finalize the file. A crash or full disk may leave an unfinished `.part` file.

### Long recordings

**Auto split** defaults to **Single file**. Choose 5, 15, 30 or 60 minutes to create numbered parts in a private session folder. The same capture session and encoders run across every boundary. Each video part starts with a keyframe, so duration is approximate. Completed files become available during recording. Splitting does not reduce total disk usage.

Use WebM for the closest match to the original audio duration. MP4 may include codec padding. In [split MP4 tests](docs/testing.md#debian-unstable-follow-up), FFmpeg 9.1 trimmed a small amount of audio during playback. A player opening separate files can pause between them. The continuity tests below check the actual decoded media. Hardware overload, device disconnection and power loss can still interrupt capture.

## Build an Ubuntu package

Install the [build dependencies](docs/ubuntu.md), then run `./build-deb.sh` and `./install.sh`. The installer uses APT to resolve runtime dependencies. Use the portal backend for your desktop and keep your existing audio service.

## Compatibility and troubleshooting

Click **Compatibility** or run `vsar --check` from a graphical session. The report checks libraries, resources, storage, session type, portals, tray, camera metadata, audio devices and codecs without capturing media. The command checks the default folder. The window checks your current selection. A cross indicates a screen recording requirement failed and the command returns 1. An exclamation mark indicates an optional feature or inconclusive check.

| Ubuntu packages on x86-64 | Python | GTK | GStreamer | Integration tests |
| --- | --- | --- | --- | --- |
| 22.04 LTS | 3.10 | 4.6 | 1.20 | 4 profiles |
| 24.04 LTS | 3.12 | 4.14 | 1.24 | 5 profiles |
| 26.04 LTS | 3.14 | 4.22 | 1.28 | 5 profiles |

The VSAR 0.2.0 tests ran on Ubuntu 26.04, with isolated Ubuntu 22.04 and 24.04 libraries, Python and FFmpeg for the older releases. The integration suite used Xvfb, simulated portals and a tray host, and private PipeWire services on the host. It covered split capture, screenshots, the webcam overlay and audio-only recording. Real desktop dialogs, drivers and physical audio routing still need testing on each release.

Ubuntu 22.04 uses the older GTK folder chooser and lacks VP9 in its MP4 muxer. H.264 in MP4 was available on all three configurations.

- **Missing Screen or Window** — Check the desktop ScreenCast portal and PipeWire. The portal determines available source types. Restart VSAR after changing components.
- **No camera image** — Refresh the camera list, check the privacy shutter and permissions, close other camera apps and try another capture node.
- **Missing audio device** — Open the device menu again, or switch to Default. Check the system output routing and `pactl info`.
- **Unexpected Opus warning** — FFmpeg 8.0.1 sometimes reports `Error parsing Opus packet header` at the end of WebM or MKV streams. The tested files decoded with all expected audio samples. Check your own output if playback is affected.

## Testing

```sh
/usr/bin/python3 -m unittest discover
/usr/bin/python3 scripts/test_release.py
./tests/integration.sh
```

For the Flatpak test, install the matching bundle for your user and run `./tests/integration.sh --flatpak`. This checks the installed version and records from private virtual sources with the normal sandbox permissions. It verifies the duration after a pause and decodes the video and both audio tracks.

Segment tests encode numbered frames and silent audio, decode each file independently and check frame order,
keyframes, packet counts, sample totals and audio timing at each cut. The long test runs 605 seconds of media
at 15 fps with two five-minute cuts for WebM VP9 and MP4 H.264 when available. It expects exactly 9,075
ordered video frames. Additional tests stop exactly on a boundary at 60 fps and verify the decoded sample
count after splitting 605 seconds of audio-only Opus and FLAC.

The integration script requires Xvfb, xauth, dbus-daemon, gstreamer1.0-tools, pipewire-pulse and WirePlumber with the policy profile. It uses private services, a virtual display, simulated desktop portals, a tray host, virtual audio devices and test-pattern cameras. It sends a different test signal to each virtual audio device to verify track order and timing across pauses. It checks placement by reading pixels from the decoded video. See the [hardware test notes](docs/testing.md) for separate Logitech BRIO measurements.

When reporting a problem, include the Linux distribution and release, session type, format, steps and relevant diagnostic lines. Remove private paths and device names from the report. [Open an issue](https://github.com/gabriel-moisa/vsar/issues).

## License and credits

VSAR is free and open source under the [MIT License](LICENSE). System dependencies retain their own licenses.

Made with vibe coding in collaboration with OpenAI Codex.
