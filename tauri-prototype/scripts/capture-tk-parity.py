"""Capture the native Tk cover grid from the same eight records as Tauri."""
from contextlib import closing
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tkinter as tk

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app.infrastructure.database import initialize, open_db
from app.ui.window import Catalog
from tests.screen_catalog import VIEWPORT, screenshot

PROTOTYPE = ROOT / "tauri-prototype"


def same_poster(entry):
    # Stable placeholder selection shared with the Tauri cover renderer.
    seed = 2166136261
    units = entry["id"].encode("utf-16-le")
    for i in range(0, len(units), 2):
        code = int.from_bytes(units[i:i + 2], "little")
        seed = ((seed ^ code) * 16777619) & 0xffffffff
    index = (seed >> 9) & 1
    return (PROTOTYPE / "src" / "design_system" / "artwork" / f'{entry["palette"]}-{index}.png').read_bytes()


def seed_database(path, entries):
    initialize(path)
    with closing(open_db(path)) as db, db:
        for drive in sorted({entry["drive"] for entry in entries}):
            db.execute("INSERT INTO drives VALUES (?, ?, ?)", (drive, "/no-mounted-drive", "fixture"))
        for entry in entries:
            title = entry["title"]
            show = entry["kind"] == "show"
            poster = same_poster(entry)
            items = entry["episodes"] if show else [None]
            if show:
                db.execute("INSERT INTO show_details VALUES (?, ?, ?, ?, ?, ?)",
                           (title.casefold(), title, str(entry["year"]), "", "", poster))
            for item in items:
                fields = {"Category": "TV shows" if show else "Movies & videos",
                          "Title": title, "Date": str(entry["year"]), "Director": entry["creator"]}
                if item:
                    season, number = item["season"], item["number"]
                    relative = f'TV/{title}/{entry["id"]}.S{season:02d}E{number:02d}.mkv'
                    fields.update({"Title": item["title"], "Show": title, "Season": str(season),
                                   "Episode": str(number), "Overview": item["overview"],
                                   "Video codec": item["codec"], "Duration": f'0:{item["durationMinutes"]:02d}:00'})
                    drive = item["drive"]
                else:
                    relative, drive = f'Movies/{entry["id"]}.mkv', entry["drive"]
                db.execute("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?)",
                           (drive, relative, 1, relative, 1080, "1080P"))
                db.execute("INSERT INTO file_details VALUES (?, ?, ?, ?)",
                           (drive, relative, json.dumps(fields), poster))



def capture(destination):
    entries = json.loads((PROTOTYPE / "fixtures" / "catalog.json").read_text())
    with TemporaryDirectory(prefix="drive-catalog-parity-") as folder:
        database = Path(folder) / "fixture.sqlite3"
        seed_database(database, entries)
        window = tk.Tk()
        app = None
        try:
            window.geometry(f"{VIEWPORT[0]}x{VIEWPORT[1]}+24+24")
            app = Catalog(window, database)
            app.choose_inventory_view("Covers")
            window.update()
            if len(app.grid_view.covers) != len(entries):
                raise AssertionError(f"Native Tk shows {len(app.grid_view.covers)} cards, expected {len(entries)}")
            screenshot(window, destination)
        finally:
            if app is not None:
                app.close()
            else:
                window.destroy()


if __name__ == "__main__":
    capture(Path(sys.argv[1]))
