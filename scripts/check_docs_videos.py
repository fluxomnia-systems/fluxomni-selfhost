"""Check published video files without rendering scenes or decoding whole tracks."""

import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The 26.4.0 changelog embeds a pre-builder recording. Never exempt a replacement.
LEGACY = Path("docs/src/videos/user-guide/v264-overview.webm")
LEGACY_SHA256 = "5a94916360a15f2a0c581a84774aa9c83a6dd107411a4eca5feb05100ca7f68c"
VIDEO = {
    "codec_name": "vp9",
    "width": 1920,
    "height": 1080,
    "pix_fmt": "yuv420p",
    "color_space": "bt709",
    "color_range": "tv",
}


def validate(data):
    fmt = data.get("format") if isinstance(data, dict) else None
    if not isinstance(fmt, dict) or fmt.get("format_name") not in ("webm", "matroska,webm"):
        raise ValueError("expected a WebM container")
    try:
        duration = float(str(fmt.get("duration")))
    except ValueError:
        duration = math.nan
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("expected a finite positive duration")

    streams = data.get("streams")
    if (
        not isinstance(streams, list)
        or len(streams) != 2
        or not all(isinstance(s, dict) for s in streams)
    ):
        raise ValueError("expected one video and one audio stream")
    tracks = {str(s.get("codec_type")): s for s in streams}
    if tracks.get("audio", {}).get("codec_name") != "opus":
        raise ValueError("expected Opus audio")
    video = tracks.get("video", {})
    for key, expected in VIDEO.items():
        if video.get(key) != expected:
            raise ValueError(f"expected {key}={expected}, got {video.get(key)!r}")
    for key in ("r_frame_rate", "avg_frame_rate"):
        try:
            numerator, denominator = map(int, str(video.get(key)).split("/"))
        except ValueError:
            denominator = numerator = 0
        if denominator <= 0 or numerator != 30 * denominator:
            raise ValueError(f"expected {key}=30 fps, got {video.get(key)!r}")


def probe(path):
    # ffprobe uses the same demuxer name for Matroska and WebM. Check the
    # builder's EBML DocType too, so renaming a Matroska file cannot pass.
    with path.open("rb") as source:
        header = source.read(4096)
    if (
        not header.startswith(b"\x1aE\xdf\xa3")
        or b"\x42\x82\x84webm" not in header.split(b"\x18S\x80g")[0]
    ):
        raise ValueError("missing WebM DocType")
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-format_whitelist",
            "matroska,webm",
            "-of",
            "json",
            "-show_entries",
            "format=format_name,duration:stream=codec_type,r_frame_rate,avg_frame_rate,"
            + ",".join(VIDEO),
            str(path),
        ],
        capture_output=True,
        timeout=15,
        check=True,
    )
    if result.stderr:
        raise ValueError("ffprobe reported a media error")
    validate(json.loads(result.stdout))


def read_outputs(root):
    outputs = set()
    for manifest in sorted((root / "screenshots/video/scenes").glob("*.json")):
        try:
            plan = json.loads(manifest.read_text(encoding="utf-8"))
            if (
                not isinstance(plan, dict)
                or not isinstance(plan.get("scenes"), list)
                or not plan["scenes"]
            ):
                raise ValueError("expected a nonempty scene list")
            for scene in plan["scenes"]:
                if not isinstance(scene, dict) or not (scene.get("clip") or scene.get("card")):
                    raise ValueError("expected a clip or card")
            output = Path(plan.get("output") or "")
            if output in outputs:
                raise ValueError(f"duplicate output {output}")
            if (
                not output.is_relative_to("docs/src/videos")
                or ".." in output.parts
                or not (root / output).is_file()
            ):
                raise ValueError(f"missing or invalid video output {output}")
            relative = output.relative_to("docs/src/videos")
            poster = Path("docs/src/images") / relative.with_name(relative.stem + "-poster.jpg")
            if (
                plan.get("poster") != str(poster)
                or not (root / poster).is_file()
                or (root / poster).resolve() != root / poster
                or not (root / poster).stat().st_size
            ):
                raise ValueError(f"expected matching poster {poster}")
            outputs.add(output)
        except (ValueError, TypeError, OSError) as exc:
            raise ValueError(f"{manifest.name}: {exc}") from exc

    return outputs


def check(root):
    root = root.resolve()
    docs = root / "docs/src"
    outputs = read_outputs(root)
    if not (docs / "videos").is_dir():
        raise ValueError("missing docs video directory")
    # Discover files independently of the manifests, including unlisted additions.
    for path in sorted(docs.rglob("*")):
        if path.is_symlink() and path.is_relative_to(docs / "videos"):
            raise ValueError(f"unexpected video symlink {path}")
        if not path.is_file():
            continue
        if not path.is_relative_to(docs / "videos") and path.suffix.lower() not in {
            ".webm",
            ".mp4",
            ".mov",
            ".mkv",
            ".ogv",
            ".m4v",
            ".avi",
        }:
            continue
        output = path.relative_to(root)
        if (
            output == LEGACY
            and output not in outputs
            and hashlib.sha256(path.read_bytes()).hexdigest() == LEGACY_SHA256
        ):
            print(f"Historical recording verified by SHA-256: {output}")
            continue
        if path.suffix != ".webm":
            raise ValueError(f"{output}: expected .webm")
        if output not in outputs:
            raise ValueError(f"{output}: missing scene manifest")
        try:
            probe(path)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            raise ValueError(f"{output}: {exc}") from exc
        print(f"Verified {output}")
        outputs.remove(output)
    if outputs:
        raise ValueError(f"video output not checked: {min(outputs)}")


if __name__ == "__main__":
    try:
        check(ROOT)
    except (OSError, ValueError) as error:
        sys.exit(f"Docs video check failed: {error}")
