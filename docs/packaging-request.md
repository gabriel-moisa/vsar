# VSAR packaging requests

Debian has registered [ITP #1158935](https://bugs.debian.org/1158935) and [sponsorship request #1158943](https://bugs.debian.org/1158943). Follow the [submission status](ubuntu.md#submission-status-on-24-december-2026) and use the existing reports for follow-up.

## Debian WNPP

ITP subject

```text
ITP: vsar -- desktop screen recorder and screenshot tool
```

The maintainer is seeking review of the [signed Debian source package](https://mentors.debian.net/package/vsar/).

| Field | Value |
| --- | --- |
| Package | vsar |
| Upstream version | 0.2.0 |
| Upstream | VSAR contributors |
| Project | https://github.com/gabriel-moisa/vsar |
| Source | https://github.com/gabriel-moisa/vsar/releases/download/v0.2.0/vsar_0.2.0.orig.tar.xz |
| License | MIT (Expat) |
| Language | Python 3 |
| Section | video |

VSAR (Video Screen and Audio Recorder for Linux) is a GTK 4 application for capturing a monitor, window, selected area or webcam. It can record audio alone, mix system audio with a microphone, and save PNG screenshots. It supports a movable webcam overlay, tray controls and automatic splitting of long recordings.

The application combines a desktop portal picker, an optional live camera overlay and audio-only capture in one interface. It checks local capabilities and offers profiles based on available encoders. Captures are saved locally. Desktop capture uses PipeWire. Video processing uses GStreamer and optionally FFmpeg for H.264.

## Ubuntu Launchpad

Suggested title

```text
[needs-packaging] vsar
```

Add the `needs-packaging` tag explicitly. Include the description, project URL, source URL and license above. Link the Debian WNPP report if one exists. Explain the specific need for an Ubuntu upload if pursuing the direct route. Include the maintainer contact and a link to the proposed source package for review.
