"""Read and re-encode only a user-chosen picture; never save source bytes."""
from io import BytesIO
import os
import stat

MAX_INPUT_BYTES = 24 * 1024 * 1024
MAX_SOURCE_PIXELS = 25_000_000
MAX_COVER_BYTES = 600_000
BOUNDS = (320, 480)
FORMATS = ("PNG", "JPEG", "WEBP", "BMP", "TIFF")


def _pillow():
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise ValueError("Install the optional image tools before choosing artwork.") from None
    return Image, ImageOps


def read_local_cover(path):
    """An explicit local file selection becomes a sanitized catalog thumbnail."""
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_INPUT_BYTES:
            raise ValueError("Choose a picture file no larger than 24 MiB.")
        raw = source.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError("Choose a picture file no larger than 24 MiB.")

    Image, ImageOps = _pillow()
    try:
        with Image.open(BytesIO(raw), formats=FORMATS) as image:
            if image.width * image.height > MAX_SOURCE_PIXELS:
                raise ValueError("Choose a picture no larger than 25 megapixels.")
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError("Choose a single-image cover.")
            upright = ImageOps.exif_transpose(image)
            upright.thumbnail(BOUNDS, Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", upright.size, "#ffffff")
            artwork = upright.convert("RGBA")
            canvas.paste(artwork, mask=artwork.getchannel("A"))
            output = BytesIO()
            canvas.save(output, format="PNG", optimize=True)
    except (OSError, SyntaxError, Image.DecompressionBombError, OverflowError):
        raise ValueError("This picture could not be decoded as supported artwork.") from None
    result = output.getvalue()
    if len(result) > MAX_COVER_BYTES:
        raise ValueError("The thumbnail exceeds the catalog artwork size limit.")
    return result


def validated_cover(data):
    """Backstop callers: permit only bounded, decoded, metadata-free RGB PNG."""
    if type(data) is not bytes or not data or len(data) > MAX_COVER_BYTES:
        raise ValueError("Choose valid catalog artwork.")
    Image, _ = _pillow()
    try:
        with Image.open(BytesIO(data), formats=("PNG",)) as image:
            if (image.width > BOUNDS[0] or image.height > BOUNDS[1] or image.mode != "RGB"
                    or image.info or getattr(image, "n_frames", 1) != 1):
                raise ValueError("Expected normalized catalog artwork.")
            image.load()
            if image.info or image.text:
                raise ValueError("Expected metadata-free catalog artwork.")
    except (OSError, SyntaxError, Image.DecompressionBombError):
        raise ValueError("Expected valid catalog PNG artwork.") from None
    return data
