# VSAR test notes

## 0.4.2 menus, 31 December 2026

On Ubuntu with GTK 4.22.4 and Yaru-sage-dark, applying the color scheme
in 0.4.1 unloaded the theme stylesheet. In a private Wayland session the
Format menu showed text from the underlying rows. The dropdown measured
18 pixels high and had no arrow.

The same display with 0.4.2 showed an opaque menu, a separate check mark
and a 32-pixel dropdown with an arrow. Tests covered startup in Dark,
Light and System modes, repeated theme changes, device menus, Studio
and the camera selector. The tests used simulated devices, English and
Romanian labels, a headless Wayland compositor and Xvfb. The integration
test checks menu sizing relative to the label font and restores the
desktop theme when System is selected.

## 0.4.1 local builds, 31 December 2026

The Ubuntu 26.04 and Arch Linux runs passed 29 unit and media tests,
eight release tests and the graphical scenario. The two-track test sends
different signals to two private PipeWire devices, pauses three times and
checks the order of the decoded tracks and the timing of every Opus packet.
Two additional runs with 35 pauses each stopped during capture and while
paused. Both kept continuous 20 ms audio packets. A longer run with 20
pauses produced 60.84 seconds of audio on each track for 60.85 seconds on
the application timer.

On CachyOS Desktop 261123 in KVM, KDE Plasma 6.8.3 on Wayland offered
ScreenCast v6 and Screenshot v2. The installed native application opened
from the application menu. It saved a 1280 × 800 PNG, a 38.90 second
recording of one 800 × 634 window and a 9.58 second recording of the
1280 × 800 monitor. The tray menu started, paused, resumed and stopped
the monitor recording. The GNOME 50 Flatpak saved a 5.91 second monitor
recording after stopping during a pause. All three recordings decoded as
30 fps VP9 and two continuous stereo Opus tracks at 48 kHz. The virtual
machine used emulated sound devices and had no physical camera.

In the GNOME 50 runtime tested here, the PipeWire 1.6.8 GStreamer plugin
logged a `gst_mini_object_unref` assertion on the first frame with keepalive
enabled. The application still recorded and saved, and all streams decoded.
The installed Flatpak test uses its normal permissions and private services.

Package tests used isolated x86-64 systems with cached dependencies.
Ubuntu 26.04.1 also upgraded directly from the public 0.2.0 DEB.
Debian 13, Fedora 45 and openSUSE Tumbleweed used minimal distribution
images in KVM, a virtual display and a simulated portal for recording.
The RPM tests used a disposable key trusted only in the test machines.
They covered the mandatory dependencies separately from optional tools.

The 0.4.0 updater received simulated release metadata and package bytes.
APT, Pacman, DNF and Zypper installed 0.4.1 after a damaged download was
rejected. User preferences survived the upgrade. The Flatpak updater also
rejected damaged bytes and saved the verified bundle. The test installed
that bundle with the host's Flatpak CLI. It did not exercise a graphical
software center or a published 0.4.1 download.

## 0.4.0 local build, 31 December 2026

An installed Arch package ran on a CachyOS Desktop 261123 live image in a
KVM virtual machine without network or host disks. The KDE Plasma 6.8.3
Wayland session exposed ScreenCast v6. The test selected a monitor in the
desktop portal, recorded, paused, resumed and saved. FFprobe reported 4.63
seconds of 1280 × 800 VP9 at 30 fps with 48 kHz stereo Opus. The guest used
virtual audio. This test preceded the final translations and updater.

The expanded Ubuntu test suite covers replay rotation, retention of damaged
files during recovery, thumbnails, version parsing, update cancellation,
asset names and rejection of corrupt downloads. The private desktop scenario
checks scheduled start, automatic stop, mute, gain, two separate audio tracks,
drawing, logo, replay, history and the global shortcut request and activation
with a simulated portal. No remote installation runs in the tests.
RPM packaging checks do not replace testing on Fedora and openSUSE.
See the [Fedora PipeWire plugin](https://packages.fedoraproject.org/pkgs/pipewire/pipewire-gstreamer/)
and [openSUSE package list](https://download.opensuse.org/tumbleweed/repo/oss/x86_64/).

## 0.3.0 local build, 31 December 2026

The graphical scenario ran on Ubuntu 26.04 and in an isolated Arch userspace
with private PipeWire services and synthetic sources. It covered tray pause,
resume, repeated pauses, saving while paused, packet timing, separate meters
and restoring preferences. The pause content test switches from black to
white and enables a test signal only during pause, then decodes and checks
the output. No actual microphone or desktop is needed for these tests.

On Intel Iris Xe, H.264 VA-API preserved 9,075 numbered frames in the
605-second split test, with 29,040,640 stored AAC samples per channel.
Intel QSV did not initialize on this host. NVENC and AMD hardware were not
available. Tests do not establish throughput at full desktop resolution.
The live CachyOS results above were obtained with a later build.

## 0.2.0

Tests ran on 24 December 2026 on an x86-64 Ubuntu 26.04 host. Ubuntu 22.04 and 24.04 tests used isolated distribution libraries and executables with the same host kernel. All three configurations passed the 14 compatibility and media tests and the graphical integration scenario. The older environments used the host's private test PipeWire services.

## Long recordings

The automated test generated 605 seconds of numbered frames at 15 fps. It split at five-minute intervals and decoded each part separately. Both WebM VP9 and MP4 H.264 produced 9,075 frames in order, with no gaps or duplicate frame numbers across the two cuts. The test also checked the first keyframe of each file.

- WebM Opus produced 29,040,000 decoded samples per channel at 48 kHz.
- MP4 AAC produced 29,040,640 samples, including 640 samples of encoder padding.
- Separate audio-only WebM Opus and MKA FLAC tests preserved the expected sample counts.

These tests use generated frames and silence. They check continuity across file boundaries. They cannot guarantee delivery from an overloaded computer, a disconnected device or a full disk. FFmpeg 8.0.1 sometimes printed an Opus packet header warning at the end of a WebM or MKV stream. The sample and frame checks passed.

## Logitech BRIO

VSAR recorded short camera-only clips over USB 3 on Ubuntu 26.04 with **Fixed frame rate** enabled and audio disabled. Input rates below exclude the first 0.75 seconds of camera startup. The status indicator uses the incoming sequence numbers when the driver supplies them.

| Input | Requested fps | Measured fps | Encoder |
| --- | ---: | ---: | --- |
| 1280 × 720 | 30 | 30.00 | VP9 |
| 1920 × 1080 | 60 | 59.99 | H.264 |
| 2560 × 1440 | 30 | 29.99 | H.264 |
| 3840 × 2160 | 30 | 30.00 | H.264 |
| 4096 × 2160 | 30 | 30.02 | H.264 |

A separate 3840 × 2160 test used ten-second cuts to exercise three boundaries in a short session. The four files decoded to 300, 300, 300 and 71 frames. We measured one missing camera frame during startup and no additional sequence gaps after the first 0.75 seconds. The recording was about 13.3 MB for 32.37 seconds. Motion and lighting affect size and performance.

With dynamic frame rate enabled, automatic exposure reduced delivery to about 17 fps in the test lighting. For a small overlay, try 720p30. For smoother motion, try 1080p60 with good lighting. Check the incoming rate and any missed-frame warnings before committing to a long 4K session.

The camera settings were restored after testing. No camera footage or microphone recordings are included. For repeatable synthetic tests, see [Testing](../README.md#testing).

## Debian unstable follow-up

With FFmpeg 9.1 the test suite uses `-fps_mode passthrough` to decode the numbered video frames. Older FFmpeg releases can still use `-vsync 0`.

For MP4, distinguish stored audio from playback. A compressed audio packet can extend across a cut. The next file starts its audio slightly after its video to account for that packet. In the 605-second H.264 test, FFmpeg 9.1 also trimmed 512 samples (10.67 ms) from the end of the second file during normal decoding. All 9,075 video frames and the expected audio packets were present. The stored audio decoded with manual trimming matched the original sequence length plus 640 samples of final AAC padding.

The tests report these trims separately and verify stored sample counts, packet counts and timestamps at each boundary. They use silence, so they do not measure audible artifacts. Choose WebM with Opus for long recordings when playback continuity is important.

## Arch Linux and CachyOS packaging

On 30 December 2026 the local package was built with makepkg and installed
with pacman in an isolated Arch Linux x86-64 userspace on the Ubuntu kernel.
Python 3.14, GTK 4.24 and GStreamer 1.28 were used. All 15 compatibility
and media tests passed there and on Ubuntu 26.04, along with the graphical
integration scenario on both systems. The test uses private PipeWire
services and simulated portal responses. Arch integration also needs
xorg-server-xvfb, xorg-xauth, wireplumber, pipewire-pulse and ffmpeg.

For a real CachyOS smoke test, run `vsar --check` from the desktop session.
Check that ScreenCast offers a monitor. Record a short WebM, play it back,
then repeat with microphone and system audio. Check the portal chooser,
tray menu, PNG capture and window selection when advertised. The 0.4.1
tests above cover the virtual desktop. A physical microphone and webcam
still need a separate check on the target hardware.
