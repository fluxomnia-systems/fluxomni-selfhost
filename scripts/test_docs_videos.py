"""Metadata and publication checks using temporary fixtures only."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import check_docs_videos as videos


def metadata():
    return {
        "format": {"format_name": "matroska,webm", "duration": "39.466000"},
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "vp9",
                "width": 1920,
                "height": 1080,
                "pix_fmt": "yuv420p",
                "color_space": "bt709",
                "color_range": "tv",
                "r_frame_rate": "30/1",
                "avg_frame_rate": "30000/1000",
            },
            {"codec_type": "audio", "codec_name": "opus"},
        ],
    }


class Metadata(unittest.TestCase):
    def test_valid(self):
        data = metadata()
        videos.validate(data)
        data["format"]["format_name"] = "webm"
        data["streams"].reverse()
        videos.validate(data)

    def test_video_fields(self):
        for field, value in [
            ("codec_name", "vp8"),
            ("width", 1280),
            ("height", 720),
            ("pix_fmt", "yuv444p"),
            ("color_range", "pc"),
            ("color_space", "bt470bg"),
            ("r_frame_rate", "30000/1001"),
            ("avg_frame_rate", "25/1"),
            ("avg_frame_rate", "0/0"),
            ("r_frame_rate", None),
        ]:
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, field):
                data = metadata()
                data["streams"][0][field] = value
                videos.validate(data)

    def test_container_and_duration(self):
        for field, values in [
            ("format_name", ["matroska", "mov,mp4", "notwebm", None]),
            ("duration", ["N/A", None, "NaN", "inf", 0, -1, True]),
        ]:
            for value in values:
                with self.subTest(value=value), self.assertRaises(ValueError):
                    data = metadata()
                    data["format"][field] = value
                    videos.validate(data)

    def test_streams(self):
        video, audio = metadata()["streams"]
        for streams in [
            None,
            [],
            [video],
            [video, audio, audio],
            [video, {}],
            [video, dict(audio, codec_name="aac")],
            [None, None],
        ]:
            with self.subTest(streams=streams), self.assertRaises(ValueError):
                videos.validate(dict(metadata(), streams=streams))


class Publication(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.video = self.root / "docs/src/videos/new/example.webm"
        self.poster = self.root / "docs/src/images/new/example-poster.jpg"
        self.scene = self.root / "screenshots/video/scenes/different-name.json"
        for path in [self.video, self.poster, self.scene]:
            path.parent.mkdir(parents=True)
        self.video.write_bytes(b"\x1aE\xdf\xa3\x42\x82\x84webm")
        self.poster.write_bytes(b"fixture")
        self.plan = {
            "scenes": [{"clip": "example"}],
            "output": str(self.video.relative_to(self.root)),
            "poster": str(self.poster.relative_to(self.root)),
        }
        self.scene.write_text(json.dumps(self.plan))
        mock = patch.object(subprocess, "run")
        quiet = patch("builtins.print")
        quiet.start()
        self.addCleanup(quiet.stop)
        self.run_probe = mock.start()
        self.addCleanup(mock.stop)
        self.run_probe.return_value = subprocess.CompletedProcess(
            [], 0, json.dumps(metadata()).encode(), b""
        )

    def test_discovery(self):
        for name in [
            "video/preview/test.mp4",
            "video/clips/test.mp4",
            "recordings/user-guide/test.webm",
        ]:
            path = self.root / "screenshots" / name
            path.parent.mkdir(parents=True)
            path.touch()
        videos.check(self.root)
        self.run_probe.assert_called_once()

    def test_unlisted(self):
        self.scene.unlink()
        with self.assertRaisesRegex(ValueError, "missing scene"):
            videos.check(self.root)

    def test_poster(self):
        self.poster.unlink()
        with self.assertRaisesRegex(ValueError, "poster"):
            videos.check(self.root)

    def test_bad_manifest(self):
        for plan in [
            dict(self.plan, scenes=[]),
            dict(self.plan, poster="other.jpg"),
            dict(self.plan, output="missing.webm"),
        ]:
            self.scene.write_text(json.dumps(plan))
            with self.assertRaises(ValueError):
                videos.check(self.root)

    def test_changed_historical_recording(self):
        path = self.root / videos.LEGACY
        path.parent.mkdir(parents=True)
        path.write_bytes(b"replacement")
        with self.assertRaisesRegex(ValueError, "missing scene"):
            videos.check(self.root)

    def test_duplicate_output(self):
        self.scene.with_name("duplicate.json").write_text(json.dumps(self.plan))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            videos.check(self.root)

    def test_missing_output(self):
        self.video.unlink()
        with self.assertRaisesRegex(ValueError, "video output"):
            videos.check(self.root)

    def test_other_format(self):
        self.video.with_suffix(".mp4").touch()
        with self.assertRaisesRegex(ValueError, "expected .webm"):
            videos.check(self.root)

    def test_renamed_matroska(self):
        self.video.write_bytes(b"\x1aE\xdf\xa3\x42\x82\x88matroska")
        with self.assertRaisesRegex(ValueError, "DocType"):
            videos.check(self.root)

    def test_probe_failure(self):
        for error in [
            FileNotFoundError("ffprobe"),
            subprocess.TimeoutExpired("ffprobe", 15),
            subprocess.CalledProcessError(1, "ffprobe"),
        ]:
            self.run_probe.side_effect = error
            with self.assertRaisesRegex(ValueError, "example.webm"):
                videos.check(self.root)

    def test_invalid_probe_output(self):
        for stdout, stderr in [
            (b"invalid", b""),
            (b"null", b""),
            (json.dumps(metadata()).encode(), b"error"),
        ]:
            self.run_probe.return_value = subprocess.CompletedProcess([], 0, stdout, stderr)
            with self.assertRaisesRegex(ValueError, "example.webm"):
                videos.check(self.root)
