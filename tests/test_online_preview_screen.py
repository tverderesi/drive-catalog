"""Exercise selecting a result and changing an episode in the real dialog."""
import threading
import time
import tkinter as tk
from tkinter import ttk
import unittest

from app.infrastructure.online_metadata import Match
from app.ui.online_lookup import open_lookup


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class OnlinePreviewScreenTests(unittest.TestCase):
    def test_preview_stays_on_selected_show_and_cannot_save_stale_episode(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("This screen test needs a Tk display")
        self.addCleanup(root.destroy)
        released = threading.Event()
        requested = []
        self.addCleanup(released.set)

        class Fixture:
            def search_metadata(self, *_):
                return [
                    Match("TVmaze", 18, "Different Show", "", ""),
                    Match("TVmaze", 42, "Selected Show", "", ""),
                ]

            def fetch_metadata(self, match, category, season, episode, token):
                requested.append((match.identifier, season, episode))
                released.wait(timeout=2)
                return ({"Show": match.title, "Title": "Night Shift"}, None)

        panel = open_lookup(root, Fixture(), "TV shows", "Selected.Show.S03E02.mkv", {},
                            lambda *_: None, lambda: "", lambda _: None)
        widgets = list(descendants(panel))
        table = next(widget for widget in widgets if isinstance(widget, ttk.Treeview))
        text = next(widget for widget in widgets if isinstance(widget, tk.Text))
        episode = [widget for widget in widgets if isinstance(widget, ttk.Entry) and widget.cget("width") == 4][1]
        buttons = {widget.cget("text"): widget for widget in widgets if isinstance(widget, ttk.Button)}
        search = buttons["Search online"]
        preview = buttons["Preview match"]
        save = buttons["Save to catalog"]

        def await_state(condition):
            until = time.monotonic() + 2
            while time.monotonic() < until:
                root.update()
                if condition():
                    return
                time.sleep(.02)
            self.fail("Metadata dialog did not reach the expected state")

        search.invoke()
        await_state(lambda: len(table.get_children()) == 2)
        table.selection_set("1")
        table.event_generate("<<TreeviewSelect>>")
        root.update()
        preview.invoke()
        await_state(lambda: bool(requested))
        episode.delete(0, "end")
        episode.insert(0, "3")
        released.set()
        await_state(lambda: preview.instate(["!disabled"]))
        self.assertTrue(save.instate(["disabled"]))
        self.assertEqual(requested[0], (42, "3", "2"))

        preview.invoke()
        await_state(lambda: save.instate(["!disabled"]))
        self.assertEqual(requested[1], (42, "3", "3"))
        self.assertIn("Selected show: Selected Show", text.get("1.0", "end"))
        self.assertIn("Requested episode: S03E03", text.get("1.0", "end"))
        self.assertIn("Episode title: Night Shift", text.get("1.0", "end"))
        self.assertEqual(table.selection(), ("1",))
