"""Run the public Sync dialog on a native Tk display against two disposable catalogs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from app.infrastructure.catalog_sync import publish_snapshot, read_shared_folder
from app.ui.window import Catalog
from tests.test_catalog_sync import seed


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class CatalogSyncScreenTests(unittest.TestCase):
    def test_choose_publish_and_browse_two_devices(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Library Sync screen test needs a Tk display")
        self.addCleanup(root.destroy)
        with TemporaryDirectory() as folder:
            rootdir = Path(folder)
            shared = rootdir / "shared"
            shared.mkdir()
            mac = rootdir / "mac" / "catalog.sqlite3"
            pc = rootdir / "pc" / "catalog.sqlite3"
            seed(mac, "/Volumes/not-mounted", "Example.mkv", "Mac movie")
            seed(pc, r"E:\not-mounted", "Second.mkv", "PC movie")
            publish_snapshot(pc, shared, "Fixture PC")
            app = Catalog(root, mac)
            runtime = patch("app.ui.synced_catalog.REFRESH_MS", 800)
            self.addCleanup(runtime.stop)
            runtime.start()
            app.open_sync_window()
            panel = app.sync_window
            panel.update()
            controls = list(descendants(panel))
            buttons = {child.cget("text"): child for child in controls if isinstance(child, ttk.Button)}
            table = next(child for child in controls if isinstance(child, ttk.Treeview))

            def await_rows(wanted):
                deadline = time.monotonic() + 4
                while time.monotonic() < deadline:
                    root.update()
                    if len(table.get_children()) == wanted:
                        return
                    time.sleep(.025)
                self.fail("Synced catalog did not show the expected number of entries")

            with patch("app.ui.synced_catalog.filedialog.askdirectory", return_value=str(shared)):
                buttons["Choose sync folder"].invoke()
            await_rows(1)
            self.assertEqual(table.item(table.get_children()[0], "values")[:2], ("PC movie", "Archive"))
            with patch("app.ui.synced_catalog.messagebox.askokcancel", return_value=True):
                buttons["Publish this device"].invoke()
            await_rows(2)
            self.assertEqual({table.item(item, "values")[0] for item in table.get_children()}, {"PC movie", "Mac movie"})
            self.assertEqual(len(list(app.repository.search("", "", "All types"))), 1)
            automatic = next(child for child in controls if isinstance(child, ttk.Checkbutton)
                             and child.cget("text") == "Keep publishing changes while open")
            self.assertTrue(automatic.instate(["!selected"]))
            automatic.invoke()
            app.repository.update_metadata("Archive", "Example.mkv", {"Title": "Updated Mac movie"})
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                root.update()
                states, _ = read_shared_folder(shared)
                titles = {snapshot.entries[0].tags["Title"] for _, snapshot in states.values()}
                if "Updated Mac movie" in titles:
                    break
                time.sleep(.03)
            self.assertIn("Updated Mac movie", titles)
            panel.event_generate("<Escape>")
