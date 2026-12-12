"""Build the icon atlas from a locally checked-out pinned Lucide source."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.ui.library_icons import LUCIDE_ICONS  # noqa: E402

if len(sys.argv) != 2:
    raise SystemExit("usage: python packaging/render_library_icons.py <local-lucide-checkout>")
source = Path(sys.argv[1])
atlas = Image.new("RGBA", (54 * len(LUCIDE_ICONS), 72))
with TemporaryDirectory() as temporary:
    directory = Path(temporary)
    for index, name in enumerate(LUCIDE_ICONS.values()):
        icon = (source / "icons" / f"{name}.svg").read_text().replace("currentColor", "#526b85")
        svg = directory / "icon.svg"
        svg.write_text(icon)
        for size, y in ((18, 0), (54, 18)):
            output = directory / "icon.png"
            subprocess.run(["inkscape", str(svg), f"--export-filename={output}",
                            f"--export-width={size * 4}", f"--export-height={size * 4}"],
                           check=True, stdout=subprocess.DEVNULL)
            with Image.open(output) as rendered:
                atlas.alpha_composite(rendered.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS),
                                      (index * 54, y))
            output.unlink()
atlas.save(ROOT / "app" / "assets" / "library-icons.png")
