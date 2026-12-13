"""Real Tk continuous scroll fixture; no desktop data or external services."""
import json
from contextlib import closing
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from app.infrastructure.database import initialize, open_db
from app.ui.cover_grid import ART_SIZE, ARTWORK_BATCH_SIZE, GENERATED_ART_BATCH, TILE_BATCH_SIZE
from app.ui.generated_posters import generated_poster
from app.ui.window import Catalog


class CoverScrollScreenTests(unittest.TestCase):
    def test_scroll_extends_single_grid_and_loads_only_nearby_artwork(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Continuous scroll UI regression needs a Tk display")
        app = None
        self.addCleanup(lambda: app.close() if app is not None else root.destroy())
        root.geometry("1108x710")
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "fixture.sqlite3"
            initialize(path)
            with closing(open_db(path)) as db, db:
                db.execute("INSERT INTO drives VALUES (?,?,?)", ("Fixture", temporary, "fixture"))
                for index in range(83):
                    relative = f"Movie {index:03}.mkv"
                    db.execute("INSERT INTO files VALUES (?,?,?,?,?,?)", ("Fixture", relative, index, relative, 1080, ""))
                    db.execute("INSERT INTO file_details VALUES (?,?,?,?)",
                               ("Fixture", relative, json.dumps({"Title": f"Movie {index:03}", "Date": "2024-02-03", "Director": "Example Director"}), None))
            app = Catalog(root, path)
            grid = app.grid_view
            grid.generated_covers = False
            queries = []
            def read_artwork(entries):
                queries.append(tuple(entries))
                return {}
            grid.artwork = read_artwork
            root.update()
            self.assertEqual(len(grid.covers), 83)
            self.assertFalse(app.catalog.get_children(), "Covers must not materialize hidden List rows")
            self.assertEqual(grid.loaded_count, TILE_BATCH_SIZE)
            self.assertNotIn(grid.item_key(grid.covers[-1]), grid.buttons)
            self.assertLess(len(grid.images), grid.loaded_count)
            self.assertTrue(queries and all(len(batch) <= ARTWORK_BATCH_SIZE for batch in queries))
            first_key = grid.item_key(grid.covers[0])
            first = grid.buttons[first_key]
            tile, title, subtitle, drive = grid.tiles[first_key]
            root.focus_force()
            for widget in (tile, first, title, grid.canvas):
                grid.canvas.yview_moveto(0)
                root.update()
                top = grid.canvas.canvasy(0)
                widget.event_generate("<MouseWheel>", delta=-120)
                root.update()
                self.assertGreater(grid.canvas.canvasy(0), top, f"Wheel ignored over {widget.winfo_class()}")
            try:
                grid.canvas.event_generate("<TouchpadScroll>", delta=0)
            except tk.TclError:
                pass  # Tk 8.6 doesn't expose precision scroll events.
            else:
                grid.canvas.yview_moveto(0)
                root.update()
                top = grid.canvas.canvasy(0)
                unit = int(grid.canvas.cget("yscrollincrement"))
                first.event_generate("<TouchpadScroll>", delta=(6 << 16) | ((-17) & 0xffff))
                root.update()
                self.assertEqual(grid.canvas.canvasy(0), top)
                first.event_generate("<TouchpadScroll>", delta=(-9 & 0xffff))
                root.update()
                self.assertEqual(grid.canvas.canvasy(0) - top, unit, "Small vertical deltas did not accumulate")
                first.event_generate("<TouchpadScroll>", delta=12 << 16)
                root.update()
                self.assertEqual(grid.canvas.canvasy(0) - top, unit, "A horizontal gesture scrolled the grid")
                first.event_generate("<TouchpadScroll>", delta=26)
                root.update()
                self.assertEqual(grid.canvas.canvasy(0), top, "Precision scroll-up moved the wrong way")
            grid.canvas.yview_moveto(0)
            root.update()
            self.assertEqual(title.cget("text"), "Movie 000 (2024)")
            self.assertEqual(subtitle.cget("text"), "Example Director")
            self.assertEqual(drive.cget("text"), "Fixture")
            self.assertTrue(drive.cget("image"))
            first.invoke()
            self.assertIsNotNone(app.selected_entry())
            # An arrow at the loaded boundary materializes the next card.
            before = grid.loaded_count
            past = grid.item_key(grid.covers[before])
            grid.move_focus(grid.item_key(grid.covers[before - 1]), 1)
            root.update()
            self.assertEqual(grid.selected_item, past)
            self.assertGreater(grid.loaded_count, before)
            # Pulling the scrollbar downward extends the same gallery, not a new page.
            for _ in range(10):
                grid.canvas.yview_moveto(1)
                root.update()
                if grid.loaded_count == len(grid.covers):
                    break
            self.assertEqual(grid.loaded_count, len(grid.covers))
            grid.canvas.yview_moveto(1)
            root.update()
            self.assertIs(grid.buttons[first_key], first)
            self.assertNotIn(first_key, grid.images)
            self.assertIn(grid.item_key(grid.covers[-1]), grid.images)
            self.assertLess(len(grid.images), 40)
            self.assertFalse(any(isinstance(child, ttk.Button) for child in grid.winfo_children()))
            grid.canvas.yview_moveto(0)
            root.update()
            self.assertIn(first_key, grid.images)
            app.window.focus_force()
            first.focus_set()
            root.update()
            shortcut = "<Command-equal>" if root.tk.call("tk", "windowingsystem") == "aqua" else "<Control-equal>"
            self.assertTrue(app.window.bind(shortcut))
            default_font = grid.caption_fonts["Title"].cget("size")
            anchor = grid.selected_item
            first.event_generate("<MouseWheel>", delta=120, state=0x4)
            root.update()
            larger = grid.art_size
            self.assertGreater(larger[0], ART_SIZE[0])
            self.assertGreater(grid.caption_fonts["Title"].cget("size"), default_font)
            self.assertEqual(grid.selected_item, anchor)
            self.assertTrue(grid.handle_trackpad_magnification(-.17))
            root.update()
            self.assertEqual(grid.art_size, ART_SIZE)
            app.toggle_sidebar()
            self.assertNotIn(str(app.sidebar), app.body.panes())
            app.toggle_sidebar()
            self.assertEqual(app.body.panes()[0], str(app.sidebar))
            app.toggle_inspector()
            self.assertNotIn(str(app.inspector_host), app.body.panes())
            app.toggle_inspector()
            self.assertEqual(app.body.panes()[-1], str(app.inspector_host))
            app.search.set("Movie 001")
            app.refresh()
            root.update()
            self.assertEqual(grid.loaded_count, 1)
            self.assertEqual(grid.canvas.yview(), (0.0, 1.0))


class PosterResponsivenessTests(unittest.TestCase):
    def test_visible_posters_load_without_blocking_tk_and_discard_old_search(self):
        png = generated_poster("control")
        if png is None:
            self.skipTest("Generated artwork requires Pillow")
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Artwork UI regression needs a Tk display")

        release = Event()
        started = Event()
        next_started = Event()
        release_next = Event()
        batches = []
        app = None
        def cleanup():
            release.set()
            release_next.set()
            if app is not None:
                app.close()
            else:
                root.destroy()
        self.addCleanup(cleanup)

        def draw(requests, _):
            batches.append(tuple(requests))
            if len(batches) == 1:
                started.set()
                gate = release
            else:
                next_started.set()
                gate = release_next
            if not gate.wait(4):
                raise AssertionError("Artwork test did not release the worker")
            return [(item, png) for item, _ in requests]

        def until(condition):
            deadline = monotonic() + 3
            while not condition() and monotonic() < deadline:
                root.update()
                sleep(.005)
            self.assertTrue(condition())

        with TemporaryDirectory() as temporary, patch("app.ui.cover_grid.generate_batch", side_effect=draw):
            path = Path(temporary) / "fixture.sqlite3"
            initialize(path)
            with closing(open_db(path)) as db, db:
                db.execute("INSERT INTO drives VALUES (?,?,?)", ("Fixture", temporary, "fixture"))
                db.executemany("INSERT INTO files VALUES (?,?,?,?,?,?)", [
                    ("Fixture", f"Movie {i:03}.mkv", i+1, f"fixture:{i}", 1080, "") for i in range(40)
                ])
            root.geometry("1108x710")
            app = Catalog(root, path)
            grid = app.grid_view
            until(started.is_set)
            root.update()
            self.assertFalse(grid.poster_future[1].done())
            self.assertTrue(grid.images)
            old_epoch = grid.poster_epoch
            app.search.set("Movie 039")
            app.refresh()
            root.update()
            self.assertGreater(grid.poster_epoch, old_epoch)
            self.assertEqual(len(grid.covers), 1)
            key = grid.item_key(grid.covers[0])
            self.assertEqual(app.catalog.entries[key][1], "Movie 039.mkv")
            self.assertFalse(grid.poster_future[1].done())
            self.assertIn(grid.images[key], grid.placeholders.values())

            release.set()
            until(next_started.is_set)
            self.assertIn(grid.images[key], grid.placeholders.values(), "The previous search painted the new result")
            release_next.set()
            until(lambda: key in grid.images and grid.images[key] not in grid.placeholders.values())
            self.assertEqual(len(grid.images), 1)
            self.assertTrue(all(len(batch) <= GENERATED_ART_BATCH for batch in batches))
            self.assertTrue(any("Movie 039.mkv" in identity for _, identity in batches[-1]))
            grid.buttons[key].invoke()
            self.assertEqual(app.selected_entry()[1], "Movie 039.mkv")
            app.choose_inventory_view("List")
            row, = app.catalog.get_children()
            self.assertEqual(app.catalog.entries[row][1], "Movie 039.mkv")
