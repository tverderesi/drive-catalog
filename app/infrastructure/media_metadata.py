"""Read selected media tags and cache small local artwork previews."""
import json
import subprocess
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from app.domain.media_tags import video_bit_depth

TAGS = {
    "title": "Title", "artist": "Artist", "album": "Album",
    "album_artist": "Album artist", "track": "Track", "disc": "Disc",
    "genre": "Genre", "date": "Date", "director": "Director", "show": "Show",
    "season_number": "Season", "episode_sort": "Episode",
}
IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp")


def run_tool(command):
    try:
        return subprocess.run(command, capture_output=True, check=True, timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.SubprocessError):
        return b""


@lru_cache(maxsize=128)
def thumbnail(ffmpeg, path, stream):
    if not ffmpeg:
        return b""
    data = run_tool([
        ffmpeg, "-v", "error", "-nostdin", "-protocol_whitelist", "file,pipe",
        "-i", str(path), "-map", f"0:{stream}", "-frames:v", "1",
        "-vf", "scale=240:240:force_original_aspect_ratio=decrease",
        "-c:v", "png", "-threads", "1", "-f", "image2pipe", "pipe:1",
    ])
    return data if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) <= 300_000 else b""


def read_picture(path):
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return {}, b""
    try:
        with Image.open(path) as picture:
            exif = picture.getexif()
            result = {"Dimensions": f"{picture.width} × {picture.height}", "Image format": picture.format}
            for tag, label in ((271, "Camera make"), (272, "Camera model"), (306, "Image date")):
                if exif.get(tag):
                    result[label] = str(exif[tag])[:250]
            # Explicit scans can cache a small image, never the original or its EXIF.
            if picture.width * picture.height > 40_000_000:
                return result, b""
            try:
                picture.thumbnail((112, 112))
                upright = ImageOps.exif_transpose(picture).convert("RGBA")
                clean = Image.new("RGBA", upright.size)
                clean.paste(upright)
                output = BytesIO()
                clean.save(output, format="PNG")
                return result, output.getvalue()
            except (OSError, ValueError, SyntaxError):
                return result, b""
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return {}, b""


def inspect_media(path, ffprobe, ffmpeg, picture=False, audio=False):
    info, preview = read_picture(path) if picture else ({}, b"")
    if not ffprobe and not ffmpeg:
        return info, 0, preview

    raw = run_tool([
        ffprobe, "-v", "error", "-protocol_whitelist", "file,pipe", "-show_format",
        "-show_streams", "-of", "json", str(path),
    ]) if ffprobe else b""
    try:
        probe = json.loads(raw) if raw else {}
    except (ValueError, RecursionError):
        probe = {}
    container = probe.get("format", {})
    streams = probe.get("streams", [])
    tags = {key.casefold(): value for key, value in container.get("tags", {}).items()}
    for key, label in TAGS.items():
        if tags.get(key):
            info[label] = str(tags[key])[:250]
    try:
        seconds = int(float(container["duration"]))
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        info["Duration"] = f"{hours}:{minutes:02d}:{seconds:02d}"
    except (KeyError, ValueError, OverflowError, TypeError):
        pass
    height = 0
    cover = None
    primary_video = primary_audio = False
    for stream in streams:
        kind = stream.get("codec_type")
        codec = stream.get("codec_name")
        if kind == "video" and stream.get("disposition", {}).get("attached_pic"):
            if cover is None:
                cover = stream["index"]
        elif kind == "video" and not primary_video:
            primary_video = True
            width, pixels = stream.get("width", 0), stream.get("height", 0)
            if width and pixels and "Dimensions" not in info:
                info["Dimensions"] = f"{width} × {pixels}"
                if not picture and not audio:
                    height = pixels
            if not picture:
                if codec:
                    info["Video codec"] = codec
                depth = video_bit_depth(stream)
                if depth:
                    info["Video bit depth"] = depth
                order = stream.get("field_order")
                if order in ("progressive", "tt", "bb", "tb", "bt"):
                    info["Video field order"] = order
        elif kind == "audio" and not primary_audio:
            primary_audio = True
            if not picture:
                if codec:
                    info["Audio codec"] = codec
                channels = stream.get("channels")
                if type(channels) is int and 1 <= channels <= 64:
                    info["Audio channels"] = channels
                layout = stream.get("channel_layout")
                if isinstance(layout, str) and 0 < len(layout) <= 40:
                    info["Audio layout"] = layout
            if stream.get("sample_rate"):
                info["Sample rate"] = f"{stream['sample_rate']} Hz"
    if picture:
        return info, 0, preview
    if cover is not None:
        image = thumbnail(ffmpeg, path, cover)
        if image:
            info["Artwork source"] = "Embedded cover"
            return info, height, image
    for stem in (path.stem, *(("cover", "folder") if audio else ("poster",))):
        for suffix in IMAGE_SUFFIXES:
            sidecar = path.with_name(stem + suffix)
            try:
                available = not sidecar.is_symlink() and sidecar.is_file()
            except OSError:
                available = False
            if available:
                image = thumbnail(ffmpeg, sidecar, 0)
                if image:
                    info["Artwork source"] = sidecar.name
                    return info, height, image
    return info, height, b""
