"""Track frame identities and audio coverage across independently decoded files."""
from functools import lru_cache
import json
from math import ceil
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from gi.repository import GLib
from vsar import media
from vsar.media import Gst
from vsar.segments import Output


def numbered_video(source, frames, fps):
    """Encode the frame number in sixteen vertical black and white stripes."""
    ids = iter(range(frames))

    def feed(appsrc, size):
        index = next(ids, None)
        if index is None:
            appsrc.emit("end-of-stream")
            return
        row = b"".join(bytes([235 if index & (1 << bit) else 16]) * 10 for bit in range(16))
        buffer = Gst.Buffer.new_wrapped(row * 90)
        buffer.pts = index * Gst.SECOND // fps
        buffer.duration = (index + 1) * Gst.SECOND // fps - buffer.pts
        appsrc.emit("push-buffer", buffer)

    source.connect("need-data", feed)


@lru_cache(maxsize=1)
def passthrough_options():
    # FFmpeg 4.4 only has -vsync, while FFmpeg 9 dropped that option.
    help_text = subprocess.check_output(
        ["ffmpeg", "-hide_banner", "-h", "full"], stderr=subprocess.STDOUT)
    if any(line.startswith(b"-fps_mode") for line in help_text.splitlines()):
        return ("-fps_mode", "passthrough")
    return ("-vsync", "0")


def decode_numbers(path):
    # No player frame-rate correction or resampling between segments.
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", path, "-an", *passthrough_options(), "-vf",
        "scale=16:1:flags=area", "-pix_fmt", "gray", "-f", "rawvideo", "-"])
    return [sum((value > 128) << bit for bit, value in enumerate(raw[i:i+16]))
            for i in range(0, len(raw), 16)]


class Segments(unittest.TestCase):
    def test_stop_with_blocked_pads(self):
        # No source will accept EOS until every other source and the GTK
        # caller also reach the rendezvous. A serial stop would deadlock.
        pipeline = Mock()
        sources = {name: Mock() for name in ("screen", "audio0", "audio1")}
        pipeline.get_by_name.side_effect = sources.__getitem__
        pads = [src.get_static_pad.return_value for src in sources.values()]
        pending = threading.Barrier(len(pads) + 1, timeout=3)

        def wait_for_others(event):
            try:
                pending.wait()
            except threading.BrokenBarrierError:
                return False
            return True

        for pad in pads:
            pad.push_event.side_effect = wait_for_others
        with tempfile.TemporaryDirectory() as root, patch.object(media, "build_pipeline", return_value=pipeline):
            rec = media.Recording(Path(root), 30, ["monitor", "mic"], None, Mock(), Mock(), separate=True)
            rec.playing = True
            try:
                rec.stop()
                rec.stop()
                pending.wait()
                self.assertFalse(rec.set_paused(True))
                for pad in pads:
                    pad.push_event.assert_called_once()
                    self.assertEqual(pad.push_event.call_args.args[0].type, Gst.EventType.EOS)
            finally:
                rec.finish("test interrupted")

    def test_pause_content(self):
        # Only the paused interval contains white frames and a test signal.
        # Decode the result to detect leaks, including queued buffers on resume.
        parse = Gst.parse_launch
        results, levels = [], []

        def synthetic(text):
            text = text.replace("pipewiresrc name=screen do-timestamp=true",
                                "videotestsrc name=screen is-live=true pattern=black "
                                "! video/x-raw,width=160,height=96,framerate=30/1")
            return parse(text.replace("pulsesrc name=audio0 client-name=VSAR provide-clock=false",
                                      "audiotestsrc name=audio0 is-live=true volume=0"))

        def poll(seconds, condition=lambda: False):
            loop = GLib.MainLoop()
            end = time.monotonic() + seconds

            def check():
                if condition() or time.monotonic() >= end:
                    loop.quit()
                    return False
                return True

            GLib.timeout_add(10, check)
            loop.run()

        with tempfile.TemporaryDirectory() as root:
            with patch.object(Gst, "parse_launch", synthetic), patch.object(media, "configure_screen"), \
                    patch.object(media, "configure_audio"):
                rec = media.Recording(Path(root), 30, ["dummy"], None, lambda: None,
                                      lambda *args: results.append(args),
                                      on_level=lambda index, db: levels.append(db))
            video = rec.pipeline.get_by_name("screen")
            audio = rec.pipeline.get_by_name("audio0")
            try:
                rec.start()
                poll(4, lambda: rec.playing or results)
                self.assertTrue(rec.playing, results)
                poll(0.35)
                self.assertTrue(rec.set_paused(True))
                video.set_property("pattern", "white")
                audio.set_property("volume", 0.8)
                poll(0.4)
                video.set_property("pattern", "black")
                audio.set_property("volume", 0)
                poll(0.15)
                self.assertTrue(rec.set_paused(False))
                poll(0.35)
                rec.stop()
                poll(4, lambda: results)
            finally:
                rec.finish("test interrupted")
            path, error = results[0]
            self.assertIsNone(error)
            self.assertTrue(levels)
            self.assertLess(max(levels), -60)
            decode = ["ffmpeg", "-v", "error", "-i", path]
            frames = subprocess.check_output(decode + ["-an", "-vf", "scale=1:1",
                                                        "-pix_fmt", "gray", "-f", "rawvideo", "-"])
            samples = subprocess.check_output(decode + ["-vn", "-ac", "1", "-f", "u8", "-"])
            self.assertGreater(len(frames), 12)
            self.assertLess(len(frames), 34)
            self.assertLess(max(frames), 32)
            self.assertGreater(len(samples), 20000)
            self.assertLess(max(abs(n-128) for n in samples), 4)

    def test_interrupted(self):
        with tempfile.TemporaryDirectory() as root:
            out = Output(Path(root), "webm", 60)
            out.path(1).write_bytes(b"finished")
            out.path(2).write_bytes(b"partial")
            out.advance_ffmpeg()
            path, error = out.finish("interrupted")
            self.assertIsNone(path)
            self.assertIn("interrupted", error)
            self.assertEqual(out.path(1).with_suffix("").read_bytes(), b"finished")
            self.assertEqual(out.path(2).read_bytes(), b"partial")

    def test_audio_only_segments(self):
        for profile in media.available_audio_profiles():
            with self.subTest(profile=profile.title), tempfile.TemporaryDirectory() as root:
                self.capture(Path(root), profile, seconds=605, split=300)

    def test_all_profiles(self):
        for profile in media.available_profiles():
            with self.subTest(profile=profile.title), tempfile.TemporaryDirectory(prefix="VSAR 50% ") as root:
                self.capture(Path(root), profile)

    def test_stop_on_boundary(self):
        for profile in media.available_profiles():
            with self.subTest(profile=profile.title), tempfile.TemporaryDirectory() as root:
                self.capture(Path(root), profile, seconds=3, split=1, fps=60)

    def test_ten_minutes(self):
        for profile in media.available_profiles():
            if profile != media.PROFILES[0] and not profile.ffmpeg:
                continue
            with self.subTest(profile=profile.title), tempfile.TemporaryDirectory() as root:
                self.capture(Path(root), profile, seconds=605, split=300, fps=15)

    def capture(self, root, profile, seconds=3.5, split=1, fps=30):
        parse = Gst.parse_launch
        video_frames = int(seconds * fps)
        audio_frames = int(seconds * 50)
        audio_samples = audio_frames * 960

        def synthetic(text):
            text = text.replace("pipewiresrc name=screen do-timestamp=true",
                                "appsrc name=screen format=time "
                                f"! video/x-raw,format=GRAY8,width=160,height=90,framerate={fps}/1")
            text = text.replace("pulsesrc name=audio0 client-name=VSAR provide-clock=false",
                                "audiotestsrc name=audio0 wave=silence samplesperbuffer=960 "
                                f"num-buffers={audio_frames} ! audio/x-raw,rate=48000")
            return parse(text)

        loop = GLib.MainLoop()
        results = []

        def done(path, error):
            results.append((path, error))
            loop.quit()

        with patch.object(Gst, "parse_launch", synthetic), patch.object(media, "configure_screen"), \
                patch.object(media, "configure_audio"):
            rec = media.Recording(root, fps, ["dummy"], None, lambda: None, done,
                                  profile=profile, segment_seconds=split)
        audio_only = profile in media.AUDIO_PROFILES
        if audio_only:
            self.assertIsNone(rec.pipeline.get_by_name("screen"))
            self.assertIsNone(rec.pipeline.get_by_name("camera"))
        else:
            numbered_video(rec.pipeline.get_by_name("screen"), video_frames, fps)
        emitted = []

        def count_frame(pad, info):
            emitted.append(info.get_buffer().pts)
            return Gst.PadProbeReturn.OK
        if not audio_only:
            rec.pipeline.get_by_name("rate").get_static_pad("src").add_probe(
                Gst.PadProbeType.BUFFER, count_frame)
        timeout = GLib.timeout_add_seconds(90, loop.quit)
        rec.start()
        if not results:
            loop.run()
        if not results:
            rec.finish("timeout")
            self.fail("Stream did not close")
        GLib.source_remove(timeout)
        folder, error = results[0]
        self.assertIsNone(error)
        paths = sorted(folder.iterdir())
        self.assertEqual(len(paths), ceil(seconds / split))
        frames = packets = samples = 0
        numbers = []
        for index, path in enumerate(paths, 1):
            self.assertEqual(path.name, f"VSAR-{index:05d}.{profile.extension}")
            data = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_frames", "-of", "json",
                "-show_entries", "frame=media_type,key_frame,nb_samples,best_effort_timestamp_time", path]))
            video = [f for f in data["frames"] if f["media_type"] == "video"]
            audio = [f for f in data["frames"] if f["media_type"] == "audio"]
            self.assertTrue(audio)
            if audio_only:
                self.assertFalse(video)
                samples += sum(f["nb_samples"] for f in audio)
                continue
            self.assertEqual(video[0]["key_frame"], 1)
            if index > 1:
                # The next packet may straddle a keyframe. Its start time on
                # the global clock must agree with the decoded sample count.
                start = frames * 48000 / fps + float(audio[0]["best_effort_timestamp_time"]) * 48000
                self.assertAlmostEqual(start, samples, delta=48, msg=path.name)
            numbers.extend(decode_numbers(path))
            frames += len(video)
            decoded = sum(f["nb_samples"] for f in audio)
            if index > 1 and profile.extension == "mp4":
                # Only the first part needs encoder priming removed. FFmpeg 9
                # can trim the positive start offset from the end of a later
                # part too. Check the stored samples and playback separately.
                raw = json.loads(subprocess.check_output([
                    "ffprobe", "-v", "error", "-flags2:a", "+skip_manual",
                    "-select_streams", "a", "-show_frames", "-of", "json",
                    "-show_entries", "frame=nb_samples", path]))
                stored = sum(f["nb_samples"] for f in raw["frames"])
                offset = round(float(audio[0]["best_effort_timestamp_time"]) * 48000)
                trim = stored - decoded
                if trim:
                    print(f"{path.name}: player trimmed {trim} of {stored} samples", flush=True)
                    self.assertGreater(trim, 0)
                    if index < len(paths):
                        self.assertEqual(trim, offset)
                    else:
                        # The last packet may also include codec padding.
                        self.assertLess(stored + samples - audio_samples, 1024)
                        self.assertGreaterEqual(decoded + samples + offset, audio_samples)
                samples += stored
            else:
                samples += decoded
            packets += int(subprocess.check_output([
                "ffprobe", "-v", "error", "-select_streams", "a", "-count_packets",
                "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", path]))
        if audio_only:
            self.assertEqual(samples, audio_samples)
            return
        print(profile.title, len(paths), frames, packets, samples, flush=True)
        self.assertEqual(len(emitted), video_frames)
        self.assertEqual(frames, len(emitted))
        self.assertEqual(len(numbers), len(emitted))
        for i, number in enumerate(numbers):
            self.assertEqual(number, i, f"frame {i} in {profile.title}")
        self.assertGreaterEqual(samples, audio_samples)
        self.assertLess(samples - audio_samples, 1024)
        if profile.extension in ("webm", "mkv"):
            self.assertEqual(samples, audio_samples)
        self.assertEqual(packets, ceil(audio_samples / 1024) + 1
                         if profile.ffmpeg else audio_frames + 1)
