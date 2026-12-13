"""Deep gallery navigation on real Tk widgets, using only synthetic catalog data."""
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest

from app.infrastructure.database import initialize, open_db
from app.ui.cover_grid import ARTWORK_BATCH_SIZE
from app.ui.window import Catalog


class DeepCoverScrollTests(unittest.TestCase):
    def test_two_thousand_files_keep_a_bounded_grid_and_inline_episodes(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Deep scrolling needs a Tk display")
        app = None
        def cleanup():
            if app is not None:
                app.close()
            else:
                root.destroy()
        self.addCleanup(cleanup)
        root.geometry("1108x710")
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "fixture.sqlite3"
            initialize(path)
            with closing(open_db(path)) as db, db:
                db.execute("INSERT INTO drives VALUES (?,?,?)", ("Fixture", temporary, "fixture"))
                films = [f"Movie {index:04}.mkv" for index in range(1998)]
                episodes = [f"Z After Hours S01E{number:02}.mkv" for number in (1, 2)]
                db.executemany("INSERT INTO files VALUES (?,?,?,?,?,?)",
                               (("Fixture", name, index, name, 1080, "")
                                for index, name in enumerate(films + episodes)))
                db.executemany("INSERT INTO file_details VALUES (?,?,?,?)",
                               (("Fixture", name, json.dumps({"Show": "Z After Hours", "Season": "1",
                                                               "Episode": str(number)}), None)
                                for number, name in enumerate(episodes, 1)))
            app = Catalog(root, path)
            grid = app.grid_view
            grid.generated_covers = False
            queries = []
            grid.artwork = lambda entries: queries.append(tuple(entries)) or {}
            root.update()
            self.assertEqual(len(grid.covers), 1999)
            first = grid.item_key(grid.covers[0])
            last = grid.item_key(grid.covers[-1])
            self.assertIn(first, grid.buttons)
            self.assertNotIn(last, grid.buttons)
            self.assertGreater(int(grid.canvas.cget("scrollregion").split()[-1]), 32768)
            for portion in (0.15, 0.45, 0.65, 0.95, 1.0):
                grid.canvas.yview_moveto(portion)
                root.update()
                self.assertLess(len(grid.tiles), 64)
                self.assertLess(grid.cards.winfo_height(), 3000)
                if portion == 0.45:
                    top = grid.canvas.canvasy(0)
                    grid.canvas.event_generate("<MouseWheel>", delta=-120)
                    root.update()
                    self.assertGreater(grid.canvas.canvasy(0), top)
            self.assertNotIn(first, grid.buttons)
            self.assertIn(last, grid.buttons)
            self.assertTrue(queries and all(len(batch) <= ARTWORK_BATCH_SIZE for batch in queries))

            prior = grid.item_key(grid.covers[-2])
            grid.move_focus(prior, 1)
            root.update()
            self.assertEqual(grid.selected_item, last)
            self.assertTrue(grid.episode_panel.winfo_ismapped())
            self.assertEqual(grid.episode_panel.group.episode_count, 2)
            grid.open_group(grid.covers[-1], focus=True)
            root.update()
            self.assertEqual(grid.episode_panel.selection()[0], grid.covers[-1].episodes[0].item)
            self.assertGreater(grid.canvas.yview()[0], 0.95)
            grid.zoom_by(1)
            root.update()
            self.assertEqual(grid.episode_panel.group.episode_count, 2)
            self.assertTrue(grid.episode_panel.winfo_ismapped())
            self.assertGreater(grid.canvas.yview()[0], 0.95)
            self.assertLess(len(grid.tiles), 64)
            grid.back()
            root.update()  # Let Escape's focus restoration finish before the next scroll.
            grid.canvas.yview_moveto(0)
            root.update()
            self.assertIn(first, grid.buttons)
            self.assertNotIn(last, grid.buttons)
            self.assertLess(len(grid.tiles), 64)

            app.search.set("Movie 0000")
            app.refresh()
            root.update()
            self.assertFalse(grid.virtual)
            self.assertEqual(len(grid.buttons), 1)
            self.assertLess(int(grid.canvas.cget("scrollregion").split()[-1]), 3000)
