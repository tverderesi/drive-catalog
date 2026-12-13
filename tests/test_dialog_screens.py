"""Native Tk dialog keyboard and save/cancel smoke coverage (no real files/providers)."""
import os
from pathlib import Path
import subprocess
import time
import tkinter as tk
from tkinter import ttk
import unittest

from app.domain.manual_media import KEEP
from app.infrastructure.online_metadata import Match
from app.ui import file_actions
from app.ui.library_style import configure_library_style
from app.ui.manual_show_editor import open_show_editor
from app.ui.metadata_editor import edit_metadata, edit_metadata_batch
from app.ui.online_lookup import open_lookup


def descendants(parent):
    for child in parent.winfo_children():
        yield child
        yield from descendants(child)


def button(panel, label):
    return next(widget for widget in descendants(panel)
                if isinstance(widget, ttk.Button) and widget.cget("text") == label)


class TestDialogScreens(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"No Tk display: {error}")
        self.addCleanup(self.root.destroy)
        configure_library_style(ttk.Style(self.root))
        self.root.geometry("1000x780+10+10")
        self.root.update()

    def show(self, panel, name):
        self.root.update()
        capture = os.environ.get("DRIVE_CATALOG_DIALOG_CAPTURE")
        if capture:
            subprocess.run(("import", "-window", str(panel.winfo_id()), str(Path(capture) / f"{name}.png")),
                           check=True)

    def test_file_info_saves_catalog_edits_from_other_tab_and_escape_cancels(self):
        saved = []
        panel = edit_metadata(self.root, "Offline drive", "Demo.S01E02.1080p.HEVC.mkv", "TV shows",
                              {"Video codec": "hevc"}, lambda *args: saved.append(args))
        self.show(panel, "file-info")
        self.assertTrue(button(panel, "Save changes").winfo_viewable())
        self.assertTrue(all(widget.winfo_viewable() for widget in descendants(panel)
                            if isinstance(widget, ttk.Entry)))
        tabs = next(w for w in descendants(panel) if isinstance(w, ttk.Notebook))
        tabs.select(1)
        self.show(panel, "technical-details")
        tabs.select(2)
        self.show(panel, "cover-and-overview")
        overview = next(w for w in descendants(panel) if isinstance(w, tk.Text))
        overview.insert("1.0", "Fixture overview")
        button(panel, "Save changes").invoke()
        self.assertEqual(saved, [({"Overview": "Fixture overview"}, KEEP)])
        panel = edit_metadata(self.root, "Offline drive", "Demo.mkv", "TV shows", {},
                              lambda *args: saved.append(args))
        self.root.update()
        panel.focus_force()
        panel.event_generate("<Escape>")
        self.root.update()
        self.assertFalse(panel.winfo_exists())
        self.assertEqual(len(saved), 1)

    def test_show_and_batch_save_without_touching_files(self):
        saved = []
        panel = open_show_editor(self.root, None, "Example show", lambda *args: saved.append(args))
        self.show(panel, "show-info")
        next(w for w in descendants(panel) if isinstance(w, ttk.Entry)).insert(0, "Alternate title")
        button(panel, "Save Show Info").invoke()
        self.assertEqual(saved[0][0].title, "Alternate title")
        self.assertIs(saved[0][1], KEEP)
        panel = edit_metadata_batch(self.root, 4, True, saved.append)
        self.show(panel, "batch-info")
        next(w for w in descendants(panel) if isinstance(w, ttk.Checkbutton)).invoke()
        next(w for w in descendants(panel) if isinstance(w, ttk.Entry)
             and not isinstance(w, ttk.Combobox)).insert(0, "Drama")
        button(panel, "Save to 4 files").invoke()
        self.assertEqual(saved[1], {"Genre": "Drama"})

    def test_bulk_file_info_can_set_media_type_without_touching_other_fields(self):
        saved = []
        panel = edit_metadata_batch(self.root, 2, False, saved.append)
        self.show(panel, "batch-media-type")
        category = next(w for w in descendants(panel) if isinstance(w, ttk.Combobox))
        self.assertEqual(category.get(), "Leave unchanged")
        self.assertEqual(category.cget("state"), "readonly")
        category.current(category.cget("values").index("TV shows"))
        button(panel, "Save to 2 files").invoke()
        self.assertEqual(saved, [{"Category": "TV shows"}])

    def test_bulk_file_info_inspects_each_file_without_editing_it(self):
        loaded, saved = [], []
        entries = [
            ("Archive A", "Demo.S01E02.mkv", "TV shows", "", 8),
            ("Archive B", "Example.mkv", "Movies & videos", "", 12),
        ]

        def details(drive, relative):
            loaded.append((drive, relative))
            if drive == "Archive A":
                return {"Title": "First fixture", "Overview": "First overview", "Video codec": "hevc"}, None
            return {"Title": "Second fixture", "Overview": "Second overview", "Video codec": "h264"}, None

        panel = edit_metadata_batch(self.root, 2, False, saved.append, files=entries, load_details=details)
        self.show(panel, "bulk-file-info")
        self.assertEqual(loaded, [entries[0][:2]])
        tabs = next(w for w in descendants(panel) if isinstance(w, ttk.Notebook))
        self.assertEqual([tabs.tab(tab, "text") for tab in tabs.tabs()],
                         ["Bulk edits", "File metadata", "Technical details", "Cover and overview"])

        def displayed_text(index):
            pane = tabs.nametowidget(tabs.tabs()[index])
            return next(w for w in descendants(pane) if isinstance(w, tk.Text)).get("1.0", "end-1c")

        self.assertIn("First fixture", displayed_text(1))
        self.assertIn("First overview", displayed_text(3))
        self.assertTrue(any(isinstance(w, ttk.Treeview)
                            for w in descendants(tabs.nametowidget(tabs.tabs()[2]))))
        picker = next(w for w in descendants(panel) if isinstance(w, ttk.Combobox)
                      and "Archive B / Example.mkv" in w.cget("values"))
        picker.current(1)
        picker.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertEqual(loaded, [row[:2] for row in entries])
        self.assertIn("Second fixture", displayed_text(1))
        self.assertIn("Second overview", displayed_text(3))
        button(panel, "Cancel").invoke()
        self.assertEqual(saved, [])

    def test_rename_preview_returns_proposed_name_and_confirm_can_cancel(self):
        def enter_name():
            panel = self.root.grab_current()
            self.show(panel, "rename-preview")
            entry = next(w for w in descendants(panel) if isinstance(w, ttk.Entry))
            entry.delete(0, "end")
            entry.insert(0, "New fixture")
            button(panel, "Preview rename").invoke()
        self.root.after(25, enter_name)
        self.assertEqual(file_actions._rename_stem(self.root, "Old fixture", ".mkv"), "New fixture")

        def cancel_confirmation():
            panel = self.root.grab_current()
            self.show(panel, "rename-confirm")
            button(panel, "Cancel").invoke()
        self.root.after(25, cancel_confirmation)
        self.assertFalse(file_actions._confirm(self.root, "Confirm rename", "Changes the real filename.",
                                               (("Current path", "Old.mkv"), ("New path", "New.mkv")), "Rename file"))

    def test_online_search_and_preview_are_keyboard_accessible(self):
        class Fixture:
            def search_metadata(self, *_):
                return [Match("TVmaze", 42, "Example Show", "2024", "An example synopsis.")]

            def fetch_metadata(self, match, *_):
                return {"Show": match.title, "Title": "Fixture episode"}, None

        panel = open_lookup(self.root, Fixture(), "TV shows", "Example.Show.S01E02.mkv", {},
                            lambda *_: None, lambda: "", lambda _: None)
        table = next(w for w in descendants(panel) if isinstance(w, ttk.Treeview))
        entry = next(w for w in descendants(panel) if isinstance(w, ttk.Entry)
                     and not isinstance(w, ttk.Combobox))
        save = button(panel, "Save to catalog")

        def await_state(condition):
            timeout = time.monotonic() + 2
            while time.monotonic() < timeout:
                self.root.update()
                if condition():
                    return
                time.sleep(.02)
            self.fail("Online metadata dialog did not reach expected state")

        self.root.update()
        entry.focus_force()
        entry.event_generate("<Return>")
        await_state(lambda: table.selection() == ("0",))
        self.assertTrue(save.instate(["disabled"]))
        table.focus_force()
        table.event_generate("<Return>")
        await_state(lambda: save.instate(["!disabled"]))
        self.assertTrue(save.winfo_viewable())
        self.show(panel, "online-lookup")
        table.event_generate("<Escape>")
        self.root.update()
        self.assertFalse(panel.winfo_exists())
