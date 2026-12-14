"""Check pixel-exact parity between two unmodified, matching PNG screenshots."""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageChops


def compare(reference, candidate, difference_path=None):
    with Image.open(reference) as left, Image.open(candidate) as right:
        if left.format != "PNG" or right.format != "PNG":
            raise ValueError("Use lossless, unmodified PNG screenshots")
        size = {"reference_size": list(left.size), "candidate_size": list(right.size)}
        if left.size != right.size:
            return {"match": False, "reason": "size_mismatch", **size}

        delta = ImageChops.difference(left.convert("RGBA"), right.convert("RGBA"))
        red, green, blue, alpha = delta.split()
        nonzero = ImageChops.lighter(ImageChops.lighter(red, green), ImageChops.lighter(blue, alpha))
        count = left.width * left.height - nonzero.histogram()[0]
        if count and difference_path is not None:
            mask = nonzero.point(lambda value: 255 if value else 0)
            preview = Image.composite(Image.new("RGB", left.size, (255, 55, 136)),
                                      left.convert("RGB"), mask)
            preview.save(difference_path, format="PNG")
        return {"match": not count, "different_pixels": count, "bounds": nonzero.getbbox(), **size}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="Native Tk reference PNG")
    parser.add_argument("candidate", type=Path, help="Native Tauri candidate PNG")
    parser.add_argument("--diff", type=Path, help="Write a marked-up copy when pixels differ")
    args = parser.parse_args()
    if args.diff and args.diff.resolve() in (args.reference.resolve(), args.candidate.resolve()):
        parser.error("--diff must not overwrite either screenshot")
    try:
        result = compare(args.reference, args.candidate, args.diff)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result))
    return 0 if result["match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
