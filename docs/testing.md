# VSAR 0.2.0 test notes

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
