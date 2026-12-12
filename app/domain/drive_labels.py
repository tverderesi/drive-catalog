"""Physical labels are local catalog identifiers, not paths."""

PREFIXES = {
    "General": "HDD", "Movies & videos": "MOV", "TV shows": "TV",
    "Music": "MU", "Pictures": "PIC", "Games": "GAME", "Software": "SW",
    "Disc images": "DISC", "Mixed": "MIX",
}


def validate_label(label, used, previous=None):
    if not isinstance(label, str):
        raise ValueError("Enter a physical drive label.")
    value = label.strip()
    if not value or len(value) > 80 or not value.isprintable():
        raise ValueError("Enter a printable physical drive label of up to 80 characters.")
    reserved = {"all drives", *(item.casefold() for item in used if item != previous)}
    if value.casefold() in reserved:
        raise ValueError("Enter a unique physical drive label.")
    return value


def next_label(category, used):
    prefix = PREFIXES[category]
    reserved = {item.casefold() for item in used}
    for number in range(1, len(reserved) + 2):
        candidate = f"{prefix}-{number:03d}"
        if candidate.casefold() not in reserved:
            return candidate
    raise AssertionError("No available sequential label.")
