from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from app.application.service import CatalogService
from app.domain.cover_library import Cover, ShowGroup
from app.infrastructure.database import initialize, open_db
from app.infrastructure.online_metadata import Match
from app.ui.show_episode_lookup import open_show_episode_lookup


REMOTE_SHOW = Match("TVmaze", 87, "Provider title", "2020-02-01", "")
EPISODES = [
    {"season": 1, "number": 1, "name": "First", "summary": "<p>Some story</p>",
     "airdate": "2020-02-01", "url": "https://www.tvmaze.com/episodes/123/first"},
    {"season": 1, "number": 2, "name": "Second"},
    {"season": 1, "number": 3, "name": "Third candidate A"},
    {"season": 1, "number": 3, "name": "Third candidate B"},
    {"season": 0, "number": None, "name": "Unnumbered special"},
]


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class ShowEpisodeMetadataTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.db = Path(temporary.name) / "catalog.sqlite3"
        initialize(self.db)
        self.service = CatalogService(self.db)
        self.calls = []
        self.mock = patch("app.infrastructure.online_metadata._json", side_effect=self.provider)
        self.mock.start()
        self.addCleanup(self.mock.stop)
        with closing(open_db(self.db)) as db, db:
            db.executemany("INSERT INTO drives VALUES (?, ?, ?)",
                           [("Online", "/not-a-real-root", "a"), ("Unplugged", "/other-fake-root", "b")])
            self.seed(db, "Online", "Series.S01E01.mp4")
            self.seed(db, "Unplugged", "Series.S01E02.mp4")
            self.seed(db, "Unplugged", "Series.S01E03.mp4")
            self.seed(db, "Online", "Series.S01E01-E02.mp4")
            self.seed(db, "Online", "Other.S01E01.mp4")

    def provider(self, url):
        self.calls.append(url)
        if "/search/" in url:
            return [{"show": {"id": 87, "name": "Provider title", "premiered": "2020-02-01"}},
                    {"show": {"id": 91, "name": "Provider title", "premiered": "2016-02-01"}}]
        return EPISODES

    def seed(self, db, drive, path):
        tags = json.dumps({"Notes": "Keep this", "Title": "Local title"})
        db.execute("INSERT INTO files VALUES (?,?,1,'match',0,'')", (drive, path))
        db.execute("INSERT INTO file_details VALUES (?,?,?,?)", (drive, path, tags, b"original artwork"))

    def metadata(self, drive, path):
        _, row = self.service.repository.file_details(drive, path)
        return json.loads(row["fields"]), row["artwork"]

    def test_plan_finds_every_cataloged_drive_and_skips_ambiguous_files(self):
        plan = self.service.preview_show_episode_metadata("series", REMOTE_SHOW)
        self.assertEqual(self.calls, ["https://api.tvmaze.com/shows/87/episodes?specials=1"])
        self.assertEqual((plan.matched_count, len(plan.changes)), (2, 4))
        self.assertEqual({change.skipped for change in plan.changes if change.skipped},
                         {"Provider lists multiple matches", "No single season and episode number"})
        self.assertEqual(self.metadata("Online", "Series.S01E01.mp4")[0]["Title"], "Local title")
        self.assertEqual(self.service.save_show_episode_metadata(plan), 2)
        fields, artwork = self.metadata("Online", "Series.S01E01.mp4")
        self.assertEqual((fields["Title"], fields["Overview"], fields["Notes"], artwork),
                         ("First", "Some story", "Keep this", b"original artwork"))
        self.assertNotIn("Show", fields)
        self.assertEqual(self.metadata("Unplugged", "Series.S01E02.mp4")[0]["Title"], "Second")
        self.assertEqual(self.metadata("Online", "Other.S01E01.mp4")[0]["Title"], "Local title")

    def test_duplicate_local_copies_are_reviewed_separately(self):
        with closing(open_db(self.db)) as db, db:
            self.seed(db, "Unplugged", "Series.S01E01.mp4")
            self.seed(db, "Unplugged", "Series.S01E99.mp4")
        plan = self.service.preview_show_episode_metadata("series", REMOTE_SHOW)
        self.assertEqual(plan.matched_count, 3)
        self.assertIn("No exact provider match", [change.skipped for change in plan.changes])
        self.assertEqual(self.service.save_show_episode_metadata(plan), 3)
        self.assertEqual(self.metadata("Unplugged", "Series.S01E01.mp4")[0]["Title"], "First")
        self.assertEqual(self.metadata("Unplugged", "Series.S01E99.mp4")[0]["Title"], "Local title")

    def test_stale_preview_rolls_back_all_matches(self):
        plan = self.service.preview_show_episode_metadata("series", REMOTE_SHOW)
        self.service.update_metadata("Unplugged", "Series.S01E02.mp4", {"Title": "Manual edit"})
        with self.assertRaisesRegex(ValueError, "Preview again"):
            self.service.save_show_episode_metadata(plan)
        self.assertEqual(self.metadata("Online", "Series.S01E01.mp4")[0]["Title"], "Local title")

    def test_member_added_after_preview_requires_a_new_review(self):
        plan = self.service.preview_show_episode_metadata("series", REMOTE_SHOW)
        with closing(open_db(self.db)) as db, db:
            self.seed(db, "Unplugged", "Series.S01E01.mp4")
        with self.assertRaisesRegex(ValueError, "Preview again"):
            self.service.save_show_episode_metadata(plan)
        self.assertEqual(self.metadata("Online", "Series.S01E01.mp4")[0]["Title"], "Local title")

    def test_sqlite_error_rolls_back_all_matches(self):
        plan = self.service.preview_show_episode_metadata("series", REMOTE_SHOW)
        with closing(open_db(self.db)) as db, db:
            db.execute("""CREATE TRIGGER block_offline BEFORE INSERT ON metadata_overrides
                          WHEN NEW.drive = 'Unplugged' BEGIN SELECT RAISE(ABORT, 'fixture error'); END""")
        from sqlite3 import IntegrityError
        with self.assertRaisesRegex(IntegrityError, "fixture error"):
            self.service.save_show_episode_metadata(plan)
        self.assertEqual(self.metadata("Online", "Series.S01E01.mp4")[0]["Title"], "Local title")

    def test_native_dialog_requires_show_pick_preview_and_save_confirmation(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Native dialog requires a Tk display")
        self.addCleanup(root.destroy)
        group = ShowGroup("series", "Series", (Cover("one", "Online", "Series.S01E01.mp4", "Local", 1),))
        saved = []
        panel = open_show_episode_lookup(root, self.service, group, lambda: saved.append(True))
        buttons = {widget["text"]: widget for widget in descendants(panel) if isinstance(widget, ttk.Button)}
        results, preview = [widget for widget in descendants(panel) if isinstance(widget, ttk.Treeview)]
        search = buttons["Search TVmaze"]
        preview_button = buttons["Preview episode matches"]
        save = buttons["Save reviewed metadata"]
        self.assertTrue(save.instate(["disabled"]))

        def wait_for(condition):
            until = time.monotonic() + 2
            while time.monotonic() < until:
                root.update()
                if condition():
                    return
                time.sleep(.02)
            self.fail("Native dialog did not update in time")

        search.invoke()
        wait_for(lambda: results.get_children())
        self.assertTrue(preview_button.instate(["disabled"]))
        results.selection_set(results.get_children()[0])
        root.update()
        self.assertFalse(preview_button.instate(["disabled"]))
        preview_button.invoke()
        wait_for(lambda: not save.instate(["disabled"]))
        self.assertEqual(len(preview.get_children()), 4)
        self.assertEqual(self.metadata("Online", "Series.S01E01.mp4")[0]["Title"], "Local title")
        with patch("app.ui.show_episode_lookup.messagebox.askyesno", return_value=False):
            save.invoke()
        self.assertEqual(saved, [])
        results.selection_set(results.get_children()[1])
        root.update()
        self.assertTrue(save.instate(["disabled"]))
        results.selection_set(results.get_children()[0])
        root.update()
        preview_button.invoke()
        wait_for(lambda: not save.instate(["disabled"]))
        with patch("app.ui.show_episode_lookup.messagebox.askyesno", return_value=True):
            save.invoke()
        wait_for(lambda: bool(saved))
        self.assertEqual(self.metadata("Unplugged", "Series.S01E02.mp4")[0]["Title"], "Second")
