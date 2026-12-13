from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from app.application.service import CatalogService
from app.domain.manual_media import ShowDetails
from app.infrastructure.database import initialize, open_db
from app.infrastructure.manual_media import ShowDetailsRepository
from app.infrastructure.online_metadata import Match
from app.ui.window import Catalog

MATCH = Match("TVmaze", 87, "Example", "2024-05-06", "")
PICTURE = "https://static.tvmaze.com/uploads/images/medium_portrait/example.jpg"
SHOW = {"id": 87, "name": "Exact Example", "premiered": "2024-05-06", "genres": ["Comedy", "Drama"],
        "summary": "<p>Example &amp; fictional.</p>", "image": {"medium": PICTURE}}
EPISODE_PATH = "Example.S01E01.mkv"


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


def cover():
    from PIL import Image
    data = BytesIO()
    Image.new("RGB", (2, 3), color="red").save(data, "PNG")
    return data.getvalue()


class ShowInfoLookupTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "catalog.sqlite3"
        initialize(self.path)
        self.service = CatalogService(self.path)
        self.show_details = ShowDetailsRepository(self.path)
        with closing(open_db(self.path)) as db, db:
            db.execute("INSERT INTO drives VALUES (?,?,?)", ("Fixture", temporary.name, "test"))
            db.execute("INSERT INTO files VALUES (?,?,?,?,?,?)", ("Fixture", EPISODE_PATH, 40, "episode", 1080, ""))
            db.execute("INSERT INTO file_details VALUES (?,?,?,?)",
                       ("Fixture", EPISODE_PATH, json.dumps({"Show": "Example", "Title": "Episode only"}), b"episode artwork"))

    def episode_snapshot(self):
        with closing(open_db(self.path)) as db:
            tables = ("files", "file_details", "metadata_overrides")
            return tuple(tuple(tuple(row) for row in db.execute("SELECT * FROM " + table)) for table in tables)

    def test_exact_show_only_and_cover_are_previewed_before_writes(self):
        before = self.episode_snapshot()
        png = cover()
        with patch("app.infrastructure.online_metadata._json", return_value=SHOW) as get, \
                patch("app.infrastructure.online_metadata.artwork_png", return_value=png) as artwork:
            preview = self.service.preview_show_info("example", MATCH)
        get.assert_called_once_with("https://api.tvmaze.com/shows/87")
        artwork.assert_called_once_with(PICTURE)
        self.assertIsNone(self.show_details.get("example"))
        self.assertEqual(preview.details, ShowDetails("Exact Example", "2024", "Comedy, Drama", "Example & fictional."))
        self.service.save_show_info(preview)
        self.assertEqual(self.show_details.get("example").artwork, png)
        self.assertEqual(self.episode_snapshot(), before)

    def test_wrong_id_and_provider_are_refused_before_artwork_fetch(self):
        with patch("app.infrastructure.online_metadata._json", return_value={**SHOW, "id": 91}) as get, \
                patch("app.infrastructure.online_metadata.artwork_png") as artwork:
            with self.assertRaisesRegex(ValueError, "different show"):
                self.service.preview_show_info("example", MATCH)
            with self.assertRaisesRegex(ValueError, "valid TVmaze"):
                self.service.preview_show_info("example", Match("TMDB", 87, "Wrong", "", ""))
        get.assert_called_once()
        artwork.assert_not_called()
        self.assertIsNone(self.show_details.get("example"))

    def test_missing_fields_and_unavailable_artwork_keep_manual_values(self):
        png = cover()
        self.show_details.save("example", ShowDetails("Old", "2018", "Manual genre", "Manual overview"), artwork=png)
        with patch("app.infrastructure.online_metadata._json", return_value={
            "id": 87, "name": "New", "image": {"medium": "https://api.tvmaze.com/other"}
        }), patch("app.infrastructure.online_metadata.artwork_png") as art:
            preview = self.service.preview_show_info("example", MATCH)
            self.service.save_show_info(preview)
        art.assert_not_called()
        self.assertEqual(self.show_details.get("example"), ShowDetails("New", "2018", "Manual genre", "Manual overview", png))

    def test_manual_edit_after_review_rejects_stale_save(self):
        with patch("app.infrastructure.online_metadata._json", return_value={**SHOW, "image": None}):
            preview = self.service.preview_show_info("example", MATCH)
        self.show_details.save("example", ShowDetails("Manual"))
        with self.assertRaisesRegex(ValueError, "Preview again"):
            self.service.save_show_info(preview)
        self.assertEqual(self.show_details.get("example").title, "Manual")

    def test_show_button_works_without_selecting_an_episode(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Native dialog requires a Tk display")
        app = None
        self.addCleanup(lambda: app.close() if app is not None else root.destroy())
        root.geometry("1108x710")
        app = Catalog(root, self.path)
        root.update()
        group = ("show", "example")
        app.grid_view.buttons[group].invoke()
        self.assertFalse(app.show_inspector.selection())
        app.show_inspector.show_lookup.invoke()
        panel = next(child for child in root.winfo_children() if isinstance(child, tk.Toplevel))
        self.assertEqual(panel.title(), "Look up show info")
        buttons = {widget["text"]: widget for widget in descendants(panel) if isinstance(widget, ttk.Button)}
        results = next(widget for widget in descendants(panel) if isinstance(widget, ttk.Treeview))
        description = next(widget for widget in descendants(panel) if isinstance(widget, tk.Text))
        save = buttons["Save show info"]

        def wait_for(condition):
            until = monotonic() + 3
            while monotonic() < until:
                root.update()
                if condition():
                    return
                sleep(.02)
            self.fail("Native dialog did not update in time")

        def response(url):
            if "/search/" in url:
                return [{"show": SHOW}, {"show": {**SHOW, "id": 91, "premiered": "2002-01-01"}}]
            self.assertEqual(url, "https://api.tvmaze.com/shows/87")
            return SHOW

        before = self.episode_snapshot()
        with patch("app.infrastructure.online_metadata._json", side_effect=response), \
                patch("app.infrastructure.online_metadata.artwork_png", return_value=cover()):
            self.assertTrue(save.instate(["disabled"]))
            buttons["Search TVmaze"].invoke()
            wait_for(results.get_children)
            results.selection_set("0")
            root.update()
            buttons["Preview show info"].invoke()
            wait_for(lambda: not save.instate(["disabled"]))
            self.assertIn("Exact Example", description.get("1.0", "end"))
            self.assertIsNone(self.show_details.get("example"))
            results.selection_set("1")
            root.update()
            self.assertTrue(save.instate(["disabled"]))
            results.selection_set("0")
            root.update()
            buttons["Preview show info"].invoke()
            wait_for(lambda: not save.instate(["disabled"]))
            with patch("app.ui.show_episode_lookup.messagebox.askyesno", return_value=False):
                save.invoke()
                self.assertIsNone(self.show_details.get("example"))
            with patch("app.ui.show_episode_lookup.messagebox.askyesno", return_value=True):
                save.invoke()
                wait_for(lambda: not panel.winfo_exists())
        self.assertEqual(self.show_details.get("example").title, "Exact Example")
        self.assertEqual(self.episode_snapshot(), before)
