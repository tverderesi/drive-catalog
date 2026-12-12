"""Drive the actual Tk catalog using disposable data and capture review screenshots.

Run under a visible desktop or isolated X display; never opens a real catalog.
An optional approved reference seeds the same poster artwork and enables a strict
whole-client pixel comparison. Behavioural success is not visual approval.
"""
from argparse import ArgumentParser
from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch
import tkinter as tk

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageGrab

from app.infrastructure.database import initialize, open_db
from app.ui.window import Catalog
from app.ui.library_components import TOKENS

VIEWPORT = (1108, 710)
SKETCH_WINDOW = (45, 58, 1153, 768)
SHOWS = (
    ("Analog City", 12), ("Blue Meridian", 7), ("Coastline", 16), ("Field Unit", 5),
    ("Glass Dunes", 9), ("Harbor Lights", 11), ("Midnight Signal", 6), ("North Station", 8),
)
REGIONS = {
    "header": (0, 0, 1108, 63),
    "sidebar": (0, 63, 180, 662),
    "grid": (180, 63, 790, 662),
    "episodes": (790, 63, 1108, 662),
    "footer": (0, 662, 1108, 710),
}


def require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def reference_window(image):
    """Accept the original approved canvas or an already-cropped window."""
    if image.size == VIEWPORT:
        return image.copy()
    if image.size != (1200, 820):
        raise ValueError(f"Expected a 1200×820 sketch or 1108×710 crop, got {image.size}.")
    return image.crop(SKETCH_WINDOW)


def poster(index, reference):
    if reference is not None:
        x, y = 209 + index % 4 * 141, 179 + index // 4 * 232
        artwork = reference.crop((x, y, x + 122, y + 168))
    else:
        colors = ("#344b7b", "#375d5d", "#794651", "#53477b")
        artwork = Image.new("RGB", (122, 168), colors[index % len(colors)])
        draw = ImageDraw.Draw(artwork)
        for size in (80, 58, 36):
            draw.ellipse((61 - size // 2, 67 - size // 2, 61 + size // 2, 67 + size // 2),
                         outline="#eeab80", width=2)
    output = BytesIO()
    artwork.save(output, "PNG")
    return output.getvalue()


def seed(database, reference):
    initialize(database)
    with closing(open_db(database)) as db, db:
        db.executemany("INSERT INTO drives VALUES (?,?,?)",
                       [("Archive", "/unmounted/archive", "fixture"), ("Portable", "/unmounted/portable", "fixture")])
        for index, (show, count) in enumerate(SHOWS):
            artwork = poster(index, reference)
            for item in range(count):
                drive = "Portable" if item % 3 == 1 else "Archive"
                season = 1 if item < 3 else 2
                episode = item + 1 if item < 3 else item - 2
                path = f"TV/{show}/{show}.S{season:02d}E{episode:02d}.mkv"
                title = ("Pilot", "Night Shift", "Off the Air")[item] if item < 3 else f"Episode {episode}"
                db.execute("INSERT INTO files VALUES (?,?,?,?,?,?)", (drive, path, 12, path, 1080, "1080P"))
                db.execute("INSERT INTO file_details VALUES (?,?,?,?)",
                           (drive, path, json.dumps({"Title": title, "Duration": "0:45:01",
                                                               "Overview": f"Fixture description: {title}."}), artwork if item == 0 else None))


def screenshot(window, path):
    window.update()
    # Use the X window, not the root desktop. This also works on bare Xvfb.
    if window.tk.call("tk", "windowingsystem") == "x11" and shutil.which("import"):
        subprocess.run(["import", "-window", str(window.winfo_id()), str(path)], check=True)
    else:
        x, y = window.winfo_rootx(), window.winfo_rooty()
        region = (x, y, x + window.winfo_width(), y + window.winfo_height())
        ImageGrab.grab(bbox=region).save(path)
    with Image.open(path) as pixels:
        expected = window.winfo_width(), window.winfo_height()
        require(pixels.size == expected,
                f"Screenshot is {pixels.size}, expected client area {expected}; check display scaling.")


def pixel_comparison(expected, actual, output):
    if expected.size != actual.size:
        raise ValueError(f"Screenshot sizes differ: expected {expected.size}, got {actual.size}.")
    diff = ImageChops.difference(expected.convert("RGB"), actual.convert("RGB"))
    mask = ImageChops.lighter(ImageChops.lighter(*diff.split()[:2]), diff.split()[2]).point(
        [0] + [255] * 255
    )
    heatmap = Image.composite(Image.new("RGB", expected.size, "#ef2863"), actual.convert("RGB"), mask)
    heatmap.save(output / "pixel-diff.png")

    def measure(area):
        m = mask if area is None else mask.crop(area)
        different = m.histogram()[255]
        total = m.width * m.height
        return {"different": different, "total": total, "percent": round(100 * different / total, 4)}

    result = {
        "whole_window": measure(None),
        "regions": {name: measure(rect) for name, rect in REGIONS.items()},
        "difference_bounds": mask.getbbox(),
        "exact_match": mask.getbbox() is None,
    }
    (output / "pixel-report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def choose_season(root, inspector, season):
    inspector.season.set(season)
    inspector.season_filter.event_generate("<<ComboboxSelected>>")
    root.update()


def exercise(root, app, out):
    root.geometry("1108x710+24+24")
    root.update()
    require((root.winfo_width(), root.winfo_height()) == VIEWPORT, "Fixture window is not 1108×710.")
    require(len(app.drives.get_children()) == 3, "Source sidebar lacks all-drives and both fixtures.")
    app.navigation.selection_set("TV shows")
    app.select_category()
    root.update()

    grid = app.grid_view
    expected = [("show", title.casefold()) for title, _ in SHOWS]
    require(list(grid.buttons) == expected, "Title order or show grouping differs from the fixture.")
    require(grid.columns == 4, f"Expected four poster columns, got {grid.columns}.")
    require(grid.tiles[expected[0]][2].cget("text") == "2 seasons\n12 episodes",
            "The show cover did not show the count on its own line.")
    grid.buttons[expected[0]].invoke()
    inspector = app.show_inspector
    root.update()
    require(inspector.master is grid.cards and int(inspector.grid_info()["row"]) == 1,
            "Episodes did not expand directly below the selected cover row.")
    require(int(grid.tiles[expected[4]][0].grid_info()["row"]) == 2,
            "Expanding episodes did not move the next poster row below the panel.")
    require(inspector.table.item(inspector.table.get_children()[0], "text") == "S01E01",
            "All-seasons label did not format the season and episode correctly.")
    with patch("app.ui.show_episode_lookup.open_show_episode_lookup") as fetch_dialog:
        inspector.fetch.invoke()
        require(fetch_dialog.call_count == 1 and fetch_dialog.call_args.args[2].key == "analog city",
                "Fetch metadata did not use the selected show.")
    choose_season(root, inspector, "Season 1")
    rows = inspector.table.get_children()
    require(len(rows) == 3, "Season one should have three items.")
    inspector.table.selection_set(rows[1])
    root.update()
    require(inspector.winfo_ismapped() and grid.winfo_ismapped(), "Episode pane did not preserve the poster grid.")
    require(app.selected_entry()[0] == "Portable", "Wrong episode selected.")
    require(app.inspector_title.get() == "Night Shift", "The right pane does not show the selected episode.")
    info = app.inspector_description.get("1.0", "end")
    require(all(value in info for value in ("Show: Analog City", "Season: 1", "Episode: 2",
                "Duration: 0:45:01", "Fixture description: Night Shift.")),
            f"Selected episode details are missing: {info!r}")
    require(inspector.group.episode_count == 12, "Wrong selected show episode count.")
    require(len(inspector.group.drives) == 2, "Wrong selected show drive count.")
    first_screen = out / "01-inline-episode-details.png"
    screenshot(root, first_screen)
    require(inspector.table.set(rows[1], "episode") == "E02", "Visible episode column lost its label.")
    require(not inspector.table.item(rows[1], "image"), "Episode text unexpectedly depends on a raster badge.")
    require("episode" in inspector.table["displaycolumns"], "The native episode column is hidden.")
    x, y, w, h = inspector.table.bbox(rows[1])
    x += inspector.table.winfo_rootx() - root.winfo_rootx()
    y += inspector.table.winfo_rooty() - root.winfo_rooty()
    with Image.open(first_screen) as pixels:
        pixels = pixels.convert("RGB")
        require(pixels.getpixel((x + w // 2, y + h // 2)) == (228, 239, 254),
                "Selected file row did not use the soft blue highlight.")
        require(pixels.getpixel((x + 3, y + 4)) == (248, 250, 253),
                "Selected file row corner was squared off.")
        label_area = pixels.crop((x + 8, y + 19, x + 42, y + h - 19))
        label_colors = [c for _, c in label_area.getcolors(label_area.width * label_area.height)]
        require(ImageColor.getrgb(TOKENS.ink) in label_colors,
                "Episode code is not rendered visibly in the same ink as other labels.")
        require((219, 232, 250) not in label_colors, "Obsolete filled badge color appeared.")
    # Native Treeview keyboard, multiselect and context-menu behavior must survive repainting.
    root.focus_force()
    inspector.table.focus_set()
    inspector.table.focus(rows[1])
    root.update()
    inspector.table.event_generate("<Down>")
    root.update()
    require(inspector.table.selection() == (rows[2],), "Arrow navigation lost episode selection.")
    keyboard_screen = out / "07-keyboard-selection.png"
    screenshot(root, keyboard_screen)
    with Image.open(keyboard_screen) as pixels:
        kx, ky, kw, kh = inspector.table.bbox(rows[2])
        kx += inspector.table.winfo_rootx() - root.winfo_rootx()
        ky += inspector.table.winfo_rooty() - root.winfo_rooty()
        outline = pixels.convert("RGB").crop((kx, ky, kx + kw, ky + kh))
        colors = {c for _, c in outline.getcolors(outline.width * outline.height)}
        require(ImageColor.getrgb(TOKENS.focus) not in colors and ImageColor.getrgb(TOKENS.selected) in colors,
                "Keyboard selection showed an outline or lost its fill.")
    require(app.inspector_title.get() == "Off the Air", "Keyboard selection did not update the details.")
    inspector.table.selection_add(rows[1])
    root.update()
    require(len(inspector.selection()) == 2 and not inspector.bulk.instate(["disabled"]),
            "Rounded rows no longer preserve multiple selected episodes.")
    menu_calls = []
    on_menu = inspector.on_menu
    try:
        inspector.on_menu = lambda *_: menu_calls.append(inspector.selection())
        ax, ay, aw, ah = inspector.table.bbox(rows[1], "action")
        inspector.table.event_generate("<Button-1>", x=ax + aw // 2, y=ay + ah // 2)
        root.update()
        require(menu_calls and len(menu_calls[0]) == 2, "Episode action did not preserve the selected files.")
    finally:
        inspector.on_menu = on_menu

    choose_season(root, inspector, "Season 2")
    require(len(inspector.table.get_children()) == 9, "Season two should have nine items.")
    screenshot(root, out / "02-season-two.png")

    # Resizing keeps readable native episode numbers while toggling the technical column.
    old_sash = app.body.sashpos(1)
    require(inspector.wide_specs and "technical" in inspector.table["displaycolumns"],
            "Inline episode list did not show its technical details column.")
    app.body.sashpos(1, 560)
    root.update()
    require(not inspector.wide_specs and tuple(inspector.table["displaycolumns"]) == ("episode", "title", "action"),
            "Narrowing the inline panel hid the episode numbers.")
    app.body.sashpos(1, old_sash)
    root.update()

    grid.buttons[expected[0]].invoke()
    root.update()
    require(grid.current_show is None and not inspector.winfo_ismapped(),
            "Clicking the open show did not collapse its episodes.")
    grid.buttons[expected[0]].invoke()
    root.update()

    grid.descending.set(True)
    grid.reorder()
    root.update()
    require(list(grid.buttons) == list(reversed(expected)), "Descending title order did not apply.")
    screenshot(root, out / "03-title-descending.png")

    # Selecting another drive uses the same event as clicking that sidebar row.
    app.drives.selection_set(app.drives.get_children()[2])
    root.update()
    require(app.drive.get() == "Portable", "Drive selection did not apply.")
    if grid.current_show is None:
        grid.buttons[expected[0]].invoke()
    choose_season(root, inspector, "Season 1")
    require(len(inspector.table.get_children()) == 1, "Drive-filtered season should have one item.")
    require(grid.tiles[expected[0]][2].cget("text").startswith("2 seasons\n"),
            "Available season count did not update from the filtered catalog.")
    screenshot(root, out / "04-portable-only.png")

    app.drives.selection_set(app.drives.get_children()[0])
    grid.descending.set(False)
    root.geometry("900x550+24+24")
    root.update()
    require(1 <= grid.columns < 4 and grid.winfo_ismapped(), "Smaller window did not reflow the poster grid.")
    screenshot(root, out / "05-compact.png")

    # Exercise the unified search control, not just the backing variable.
    root.focus_force()
    app.focus_search()
    root.update()
    require(root.focus_get() == app.search_entry, "Find did not focus the search field.")
    app.search_entry.insert(0, "absent test title")
    require(app.search.get() == "absent test title", "Search field did not update the query.")
    if app.search_timer is not None:
        root.after_cancel(app.search_timer)
    app.run_scheduled_refresh()
    root.update()
    require(not grid.buttons and grid.current_show is None, "Search did not clear mismatched covers and stale selection.")
    screenshot(root, out / "06-empty-search.png")
    app.search_entry.event_generate("<Escape>")
    root.update()
    require(not app.search.get(), "Escape did not clear the search.")
    require(app.search_timer is not None, "Clearing the search should queue a refresh.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sketch", type=Path)
    parser.add_argument("--require-pixel-match", action="store_true")
    args = parser.parse_args()
    if args.require_pixel_match and not args.sketch:
        parser.error("--require-pixel-match also requires --sketch")
    args.output.mkdir(parents=True, exist_ok=True)
    ref = None
    if args.sketch:
        with Image.open(args.sketch) as image:
            ref = reference_window(image).convert("RGB")
    with TemporaryDirectory(prefix="drive-catalog-screen-") as temporary:
        db = Path(temporary) / "fixture.sqlite3"
        seed(db, ref)
        window = tk.Tk()
        app = None
        try:
            app = Catalog(window, db)
            exercise(window, app, args.output)
        finally:
            if app is not None:
                app.close()
            else:
                window.destroy()
    print("Seven native UI fixture states passed.")
    if ref is not None:
        with Image.open(args.output / "01-inline-episode-details.png") as image:
            result = pixel_comparison(ref, image, args.output)
        print(json.dumps(result, indent=2))
        if args.require_pixel_match and not result["exact_match"]:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
