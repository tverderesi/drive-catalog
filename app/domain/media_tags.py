"""Present technical stream measurements separately from filename guesses."""
from dataclasses import dataclass
from pathlib import PurePosixPath
import re

from app.domain.classification import VIDEO

STREAM = "File stream"
FILENAME = "Filename hint"

_CODEC_LABELS = {
    "hevc": "HEVC", "h265": "HEVC", "x265": "HEVC",
    "h264": "H.264", "avc": "H.264", "x264": "H.264",
    "av1": "AV1", "vp9": "VP9", "mpeg2video": "MPEG-2",
}
_CODEC = re.compile(r"(?<![a-z0-9])(hevc|[hx][ ._-]?26[45]|avc|av1|vp9)(?![a-z0-9])", re.I)
_RESOLUTION = re.compile(r"(?<![a-z0-9])(8k|4k|(?:4320|2160|1440|1080|720|576|480)[pi])(?![a-z0-9])", re.I)
_DEPTH = re.compile(r"(?<![a-z0-9])(8|10|12|16)[ ._-]?bit(?![a-z0-9])", re.I)
_AUDIO = re.compile(r"(?<![a-z0-9])(?:ddp?|eac3|ac3|aac|dts(?:[ ._-]?hd)?|truehd)?([257])\.([01])(?![a-z0-9])", re.I)
_DIMS = re.compile(r"([1-9][0-9]{0,4})\s*[x×]\s*([1-9][0-9]{0,4})")
_HEIGHTS = {4320, 2160, 1440, 1080, 720, 576, 480}
_LAYOUT = re.compile(r"([1-9]\.[01])(?:\((?:side|back|front|wide|wide-side)\))?", re.I)
_PIXEL_DEPTH = re.compile(r"(?:yuva?\d{3}p|gbrap?|gray)(9|10|12|14|16)(?:le|be)")
_PACKED_DEPTHS = {"p010": 10, "p012": 12, "p016": 16, "p210": 10, "p212": 12, "p216": 16,
                  "p410": 10, "p412": 12, "p416": 16}
_SUPPORTED_DEPTHS = frozenset({8, 9, 10, 12, 14, 16})


@dataclass(frozen=True)
class MediaTag:
    label: str
    source: str


def _positive_int(value):
    value = str(value)
    return int(value) if value.isascii() and value.isdecimal() and len(value) <= 5 else 0


def video_bit_depth(stream):
    """Use explicit probe depth first; only map known pixel formats."""
    reported = _positive_int(stream.get("bits_per_raw_sample"))
    if reported in _SUPPORTED_DEPTHS:
        return reported
    pix_fmt = str(stream.get("pix_fmt", "")).lower()
    planar = _PIXEL_DEPTH.fullmatch(pix_fmt)
    if planar:
        return int(planar[1])
    packed = _PACKED_DEPTHS.get(re.sub(r"(?:le|be)$", "", pix_fmt))
    if packed:
        return packed
    if re.fullmatch(r"yuvj?(?:410|411|420|422|440|444)p|nv12|nv21|yuyv422|uyvy422|gray|gbrp", pix_fmt):
        return 8
    return None


def technical_tags(path, fields):
    """Priority is fieldwise: a filename never overrides a measured attribute."""
    name = PurePosixPath(str(path).replace("\\", "/"))
    if name.suffix.lower() not in VIDEO:
        return ()
    stem = name.stem
    tags = []

    def emit(measured, inferred):
        if measured:
            tags.append(MediaTag(measured, STREAM))
        elif inferred:
            tags.append(MediaTag(inferred, FILENAME))

    codec = str(fields.get("Video codec") or "").lower().strip()
    codec_hint = _CODEC.search(stem)
    safe_codec = codec if re.fullmatch(r"[a-z][a-z0-9_]{0,23}", codec) and codec not in {"unknown", "none"} else ""
    emit(_CODEC_LABELS.get(safe_codec, safe_codec.upper()),
         _CODEC_LABELS.get(re.sub(r"[ ._-]", "", codec_hint[1].lower())) if codec_hint else None)

    dims = _DIMS.fullmatch(str(fields.get("Dimensions") or ""))
    resolution = _RESOLUTION.search(stem)
    field_order = fields.get("Video field order")
    measured_resolution = None
    if dims:
        pixels = int(dims[2])
        if pixels in _HEIGHTS and field_order == "progressive":
            measured_resolution = f"{pixels}p"
        elif pixels in _HEIGHTS and field_order in {"tt", "bb", "tb", "bt"}:
            measured_resolution = f"{pixels}i"
        else:
            measured_resolution = f"{dims[1]}×{dims[2]}"
    emit(measured_resolution, resolution[1].upper() if resolution and resolution[1][-1:].lower() == "k"
         else resolution[1].lower() if resolution else None)

    depth = _positive_int(fields.get("Video bit depth"))
    depth_hint = _DEPTH.search(stem)
    emit(f"{depth}-bit" if depth in _SUPPORTED_DEPTHS else None,
         f"{depth_hint[1]}-bit" if depth_hint else None)

    layout = str(fields.get("Audio layout") or "").lower().strip()
    channel_count = _positive_int(fields.get("Audio channels"))
    layout_match = _LAYOUT.fullmatch(layout)
    layout_channels = sum(map(int, layout_match[1].split("."))) if layout_match else None
    if layout_match and (not channel_count or layout_channels == channel_count):
        audio = layout_match[1]
    elif layout == "stereo" and channel_count in {0, 2}:
        audio = "Stereo"
    elif layout == "mono" and channel_count in {0, 1}:
        audio = "Mono"
    else:
        audio = f"{channel_count} ch" if 1 <= channel_count <= 64 else None
    audio_hint = _AUDIO.search(stem)
    emit(audio, f"{audio_hint[1]}.{audio_hint[2]}" if audio_hint else None)
    return tuple(tags)
