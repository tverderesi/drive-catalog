"""Local geometric cover art for entries without cached artwork."""
from functools import lru_cache
import hashlib
from io import BytesIO

PALETTES = (
    ((20, 34, 59), (62, 78, 132), "#f59065"),
    ((19, 50, 55), (40, 94, 102), "#90d6bf"),
    ((61, 35, 44), (126, 73, 82), "#efa497"),
    ((33, 31, 60), (78, 66, 126), "#bba4ef"),
    ((31, 44, 78), (54, 91, 148), "#e7b47d"),
    ((45, 33, 31), (105, 72, 60), "#e7b675"),
    ((34, 42, 63), (82, 97, 132), "#b5d5ec"),
    ((22, 48, 42), (53, 97, 78), "#e1d7a0"),
)


@lru_cache(maxsize=128)
def generated_poster(identity, size=(122, 168)):
    """Stable offline art. The identity is hashed, never rendered or persisted."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    seed = hashlib.blake2b(identity.encode("utf-8", errors="surrogatepass"), digest_size=8).digest()
    start, end, ink = PALETTES[seed[0] % len(PALETTES)]
    width, height = size
    supersampling = 3
    w, h = width * supersampling, height * supersampling
    image = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(image)
    for y in range(h):
        ratio = y / max(1, h - 1)
        color = tuple(round(a + (b - a) * ratio) for a, b in zip(start, end))
        draw.line((0, y, w, y), fill=color)
    scale = lambda x, y: (round(w * x), round(h * y))
    shift = (seed[2] % 12 - 6) / 100
    pattern = seed[1] % 4
    for i in range(4):
        delta = i * .065
        if pattern == 0:
            draw.arc((*scale(-.22 + delta, .12 + delta), *scale(1.13 - delta, .79 - delta)),
                     204, 350, fill=ink, width=4)
        elif pattern == 1:
            vertices = ((.5 + shift, .11 + delta), (.92 - delta, .72 - delta * .12),
                        (.08 + delta, .72 - delta * .12), (.5 + shift, .11 + delta))
            draw.line([scale(*point) for point in vertices], fill=ink, width=5, joint="curve")
        elif pattern == 2:
            draw.ellipse((*scale(.10 + delta + shift, .14 + delta), *scale(.90 - delta + shift, .72 - delta)),
                         outline=ink, width=4)
        else:
            draw.line((scale(.16 + delta, .15 + delta), scale(.71 + delta, .68 + delta)), fill=ink, width=5)
            draw.line((scale(.09 + delta, .17 + delta), scale(.63 + delta, .70 + delta)), fill=ink, width=2)
    if pattern == 0:
        draw.ellipse((*scale(.58 + shift, .26), *scale(.80 + shift, .42)), fill=ink)
    draw.line((scale(.13, .81), scale(.87, .81)), fill=ink, width=2)
    draw.rounded_rectangle((*scale(.13, .86), *scale(.53 + (seed[3] % 18) / 100, .879)), radius=3, fill=ink)
    draw.rounded_rectangle((*scale(.13, .91), *scale(.36 + (seed[4] % 11) / 100, .923)), radius=3, fill=ink)
    image = image.resize(size, Image.Resampling.LANCZOS)
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width - 1, height - 1), radius=10, fill=255)
    image.putalpha(mask)
    png = BytesIO()
    image.save(png, "PNG")
    return png.getvalue()
