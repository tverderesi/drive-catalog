"""Regenerate the checked-in desktop icon assets with Inkscape and Pillow."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image

ASSETS = Path(__file__).resolve().parents[1] / "app" / "assets"
NAME = "drive_catalog"


def main():
    with TemporaryDirectory() as directory:
        rendered_path = Path(directory) / f"{NAME}.png"
        subprocess.run(
            [
                "inkscape",
                str(ASSETS / f"{NAME}.svg"),
                f"--export-filename={rendered_path}",
                "--export-width=1024",
                "--export-height=1024",
            ],
            check=True,
        )
        with Image.open(rendered_path) as rendered:
            icon = rendered.convert("RGBA")
    icon.save(ASSETS / f"{NAME}.png", optimize=True)
    icon.save(ASSETS / f"{NAME}.icns")
    icon.save(
        ASSETS / f"{NAME}.ico",
        sizes=[(size, size) for size in (16, 32, 48, 64, 128, 256)],
    )


if __name__ == "__main__":
    main()
