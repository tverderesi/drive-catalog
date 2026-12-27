"""Exercise the normal native Linux window through visible X11 controls.

Only for an ephemeral CI desktop. No IPC mocks, app instrumentation, real
catalogs, or externally supplied media paths. OCR locates controls and proves
rendered text; the shared rehearsal independently verifies SQLite/media bytes.
"""
from collections import defaultdict
import csv
import io
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import time

HARNESS = runpy.run_path(str(Path(__file__).with_name("rehearse-fresh-window.py")))
EMPTY = "Your catalog is empty"


def normal(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def read_lines(tsv):
    groups = defaultdict(list)
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t"):
        if row["level"] == "5" and row["text"].strip():
            key = tuple(row[k] for k in ("page_num", "block_num", "par_num", "line_num"))
            groups[key].append(row)
    lines = []
    for words in groups.values():
        left = min(int(w["left"]) for w in words)
        top = min(int(w["top"]) for w in words)
        right = max(int(w["left"]) + int(w["width"]) for w in words)
        bottom = max(int(w["top"]) + int(w["height"]) for w in words)
        lines.append((" ".join(w["text"] for w in words), (left, top, right, bottom)))
    return lines


def matching_bounds(lines, phrase, below=0):
    return [
        bounds for value, bounds in lines
        if normal(phrase) in normal(value) and bounds[1] >= below
    ]


def find_text(lines, phrase, below=0):
    candidates = matching_bounds(lines, phrase, below)
    return candidates[0] if len(candidates) == 1 else None


def control_evidence(lines, label, contrast_lines):
    """Locate exactly one visible label; never resolve ambiguity by filtering OCR."""
    candidates = matching_bounds(lines, label)
    if candidates:
        return (candidates[0] if len(candidates) == 1 else None), lines
    alternative = contrast_lines()
    return find_text(alternative, label), alternative


def row_header(lines):
    return find_text(lines, "Path on drive")


def row_contains(lines, word):
    header = row_header(lines)
    return bool(header and any(normal(word) in normal(line) and bounds[1] >= header[3]
                               for line, bounds in lines))


def rendered_rows(lines, expected, absent, saved):
    # An exact label belongs in the Drive column and must align to each
    # expected row; a relative path containing the same text is not a label.
    header = row_header(lines)
    drives = [bounds for value, bounds in lines if normal(value) == "drive"]
    if header is None or len(drives) != 1:
        return False
    drive = drives[0]
    if saved and not find_text(lines, "Saved 2 files"):
        return False
    labels = [bounds for value, bounds in lines
              if normal(value) == "fictionaldrive" and bounds[1] >= header[3]
              and bounds[0] >= drive[0] - 6 and bounds[2] < header[0]]
    def matches(word):
        return any(normal(word) in normal(value) and bounds[1] >= header[3]
                   and any(abs((bounds[1]+bounds[3]) - (label[1]+label[3])) <= 20
                           for label in labels)
                   for value, bounds in lines)
    return all(matches(word) for word in expected) and not any(row_contains(lines, word)
                                                               for word in absent)


def row_evidence(raw, contrast, expected, absent, saved):
    # Both OCR passes see the same original frame. A forbidden title in either
    # fails; one pass must independently prove every positive assertion.
    if any(row_contains(lines, word) for lines in (raw, contrast) for word in absent):
        return False
    return rendered_rows(raw, expected, absent, saved) or rendered_rows(contrast, expected, absent, saved)


def command(*args, output=False):
    return subprocess.run(args, check=True, timeout=20, text=True,
                          stdout=subprocess.PIPE if output else None).stdout


def ocr_lines(image, scaled, *, contrast=False, row_contrast=False):
    # Light text on a saturated button can vanish in raw sparse-text OCR.
    # Preserve the original capture. Control and row OCR use separate
    # contrast settings because the saturated buttons and gray path text
    # require different preprocessing. The original remains unmodified.
    factor = 3 if contrast else 2
    preprocess = ("-colorspace", "Gray", "-threshold", "65%" if contrast else "70%") if (contrast or row_contrast) else ()
    command("convert", str(image), *preprocess, "-resize", f"{factor * 100}%", str(scaled))
    tsv = command("tesseract", str(scaled), "stdout", "--psm", "11", "tsv", output=True)
    return [(value, tuple(round(x / factor) for x in bounds))
            for value, bounds in read_lines(tsv)]


class Screen:
    def __init__(self, artifacts, child):
        self.artifacts = artifacts
        self.child = child

    def capture(self, name):
        image = self.artifacts / (name + ".png")
        command("import", "-window", "root", str(image))
        return ocr_lines(image, self.artifacts / "ocr-input.png")

    def wait(self, name, predicate, *, contrast_label=None, location_name=None, stable=False):
        prior = None
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if self.child.poll() is not None:
                raise RuntimeError("Native application exited before expected state")
            lines = self.capture(name)
            if contrast_label is not None:
                result, lines = control_evidence(
                    lines, contrast_label,
                    lambda: ocr_lines(self.artifacts / (name + ".png"),
                                      self.artifacts / "ocr-contrast-input.png", contrast=True))
            elif location_name is not None:
                result, lines = picker_location_evidence(
                    lines, lambda: ocr_lines(self.artifacts / (name + ".png"),
                                             self.artifacts / "ocr-contrast-input.png", contrast=True),
                    location_name)
            else:
                result = predicate(lines)
            # GTK can relayout the picker between frames. Do not click a row
            # until its OCR bounds are stable over two consecutive captures.
            if stable:
                if result and prior and all(abs(a - b) <= 2 for a, b in zip(result, prior)):
                    pass
                else:
                    prior = result
                    time.sleep(0.5)
                    continue
            if result:
                (self.artifacts / (name + ".txt")).write_text(
                    "\n".join(value for value, _ in lines) + "\n", encoding="utf-8"
                )
                return result
            time.sleep(0.5)
        raise RuntimeError(f"Rendered evidence not found: {name}")

    def click(self, bounds):
        l, t, r, b = bounds
        command("xdotool", "mousemove", str((l + r) // 2), str((t + b) // 2), "click", "1")

    def double_click(self, bounds):
        l, t, r, b = bounds
        command("xdotool", "mousemove", str((l + r) // 2), str((t + b) // 2),
                "click", "--repeat", "2", "--delay", "100", "1")

    def control(self, name, label):
        self.click(self.wait(name, lambda lines: find_text(lines, label), contrast_label=label))

    def rows(self, name, expected, absent=(), saved=False):
        def evidence(raw):
            alternate = ocr_lines(self.artifacts / (name + ".png"),
                                  self.artifacts / "ocr-row-input.png", row_contrast=True)
            if row_evidence(raw, alternate, expected, absent, saved):
                (self.artifacts / (name + "-contrast.txt")).write_text(
                    "\n".join(value for value, _ in alternate) + "\n", encoding="utf-8")
                return True
            return False
        self.wait(name, evidence)


def picker_folder_bounds(lines, name):
    # Only an exact folder row, not a path typed into the location field.
    if not find_text(lines, "Home") or not find_text(lines, "Cancel"):
        return None
    candidates = [bounds for value, bounds in lines if normal(value) == normal(name)]
    return candidates[0] if len(candidates) == 1 else None


def picker_location_bounds(lines, name):
    # A row is not a selected current directory. Require the folder breadcrumb
    # above the file-list Name header and the active chooser's Cancel button.
    header = find_text(lines, "Name")
    if not header or not find_text(lines, "Cancel"):
        return None
    allowed = {normal(name), normal("home " + name)}
    candidates = [bounds for value, bounds in lines
                  if normal(value) in allowed and bounds[3] < header[1]]
    return candidates[0] if len(candidates) == 1 else None


def picker_location_evidence(raw, contrast_lines, name):
    # The GTK breadcrumb itself is readable while the faint Name header can
    # disappear from the raw OCR (run 52171430935). Require one complete pass
    # independently establishing the same-frame breadcrumb/header relationship.
    result = picker_location_bounds(raw, name)
    if result:
        return result, raw
    allowed = {normal(name), normal("home " + name)}
    if sum(normal(value) in allowed for value, _ in raw) > 1:
        return None, raw
    alternate = contrast_lines()
    return picker_location_bounds(alternate, name), alternate


def choose_fixture(screen, media, env):
    # GTK's select-folder dialog can leave a typed directory path completed
    # with a trailing slash while Open stays disabled (run 52168365413).
    # Navigate using the visible Home sidebar, then enter and prove the fixture
    # directory before accepting. Mere row visibility or a single click is not selection.
    if (media.parent != Path(env["HOME"]) or media.name != "Fictional Drive"
            or not media.is_dir() or media.is_symlink()):
        raise RuntimeError("Picker fixture must be the isolated Home's real Fictional Drive folder")
    screen.control("add-picker-home", "Home")
    row = screen.wait("add-fixture-row", lambda lines: picker_folder_bounds(lines, media.name),
                      stable=True)
    screen.double_click(row)
    screen.wait("add-fixture-location", lambda lines: picker_location_bounds(lines, media.name),
                location_name=media.name, stable=True)
    screen.control("add-open", "Open")


def observe(artifacts, stage, binary, root, env, media):
    with (artifacts / (stage + ".log")).open("w") as log:
        child = subprocess.Popen([str(binary)], cwd=root / "home", env=env,
                                 stdout=log, stderr=subprocess.STDOUT)
        screen = Screen(artifacts, child)
        try:
            if stage in ("cancel", "add"):
                screen.wait(stage + "-empty", lambda lines: find_text(lines, EMPTY))
                screen.control(stage + "-add-drive", "Add Drive")
                cancel = screen.wait(stage + "-picker", lambda lines: find_text(lines, "Cancel"))
                if stage == "cancel":
                    screen.click(cancel)
                    screen.wait("cancel-empty-after", lambda lines: find_text(lines, EMPTY)
                                and not find_text(lines, "Cancel"))
                else:
                    choose_fixture(screen, media, env)
                    screen.rows("add-result", ("Paper Moon.mkv", "North Star"), saved=True)
            elif stage == "offline":
                screen.rows("offline-start", ("Paper Moon.mkv", "North Star"))
                for term, expected, absent in (
                    ("Paper Moon", "Paper Moon.mkv", "North Star"),
                    ("North Star", "North Star", "Paper Moon"),
                ):
                    if term == "Paper Moon":
                        screen.control("offline-search-input", "Search title, drive, or path")
                    command("xdotool", "key", "ctrl+a")
                    command("xdotool", "type", "--clearmodifiers", term)
                    command("xdotool", "key", "Return")
                    screen.rows("offline-" + term.replace(" ", "-"), (expected,), (absent,))
            else:
                raise RuntimeError("Unexpected phase")
            # A real window-manager close, not a process kill.
            command("xdotool", "key", "alt+F4")
            if child.wait(timeout=20) != 0:
                raise RuntimeError("Native process did not exit cleanly")
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=10)


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true" or not os.environ.get("DISPLAY"):
        raise RuntimeError("Run only on a disposable GitHub Actions X11 desktop")
    if len(sys.argv) != 3:
        raise RuntimeError("Usage: rehearse-fresh-window-ci.py BINARY ARTIFACTS")
    binary, artifacts = map(lambda x: Path(x).resolve(), sys.argv[1:])
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise RuntimeError("Normal Tauri executable required")
    artifacts.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="drive-catalog-window-") as tmp:
        HARNESS["rehearse"](binary, Path(tmp).resolve(), os.environ,
                            observe=lambda *args: observe(artifacts, *args))
    print("PASS: real Linux picker cancel, scan, offline native relaunch and byte guards")


if __name__ == "__main__":
    main()
