"""Rebuild the Tauri placeholder assets with the original Tk poster renderer."""
from hashlib import blake2b
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT))
from app.ui.generated_posters import generated_poster

VARIANTS = {
    "amber-0": (5, 3), "amber-1": (4, 0),
    "blue-0": (4, 2), "blue-1": (6, 1),
    "green-0": (1, 0), "green-1": (7, 3),
    "violet-0": (3, 1), "violet-1": (3, 2),
}


def art_identity(palette, pattern):
    for number in range(10000):
        identity = f"tauri-classic-poster:{number}"
        seed = blake2b(identity.encode(), digest_size=8).digest()
        if (seed[0] % 8, seed[1] % 4) == (palette, pattern):
            return identity
    raise RuntimeError("Cannot find a matching poster identity")


def generate(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, (palette, pattern) in VARIANTS.items():
        artwork = generated_poster(art_identity(palette, pattern))
        if not artwork:
            raise RuntimeError("Pillow is required to reproduce the original Tk artwork")
        (directory / f"{name}.png").write_bytes(artwork)


if __name__ == "__main__":
    generate(PROJECT / "tauri-prototype" / "src" / "design_system" / "artwork")
