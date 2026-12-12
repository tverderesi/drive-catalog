"""Native control theme contract, exercised when a Tk display is present."""

import tkinter as tk
from tkinter import ttk
import unittest

from app.ui.library_components import TOKENS, library_menu
from app.ui.library_style import configure_library_style


class LibraryComponentTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("A Tk display is required for native styling checks")
        self.addCleanup(self.root.destroy)
        self.style = ttk.Style(self.root)
        configure_library_style(self.style)

    def test_dialog_controls_inherit_intents_and_input_states(self):
        result = []
        field = ttk.Entry(self.root)
        field.insert(0, "Example")
        button = ttk.Button(self.root, text="Save", style="Primary.TButton",
                            command=lambda: result.append(field.get()))
        ghost = ttk.Button(self.root, text="Cancel", style="Ghost.TButton")
        for control in (field, button, ghost):
            control.pack()
        self.root.update()
        button.invoke()
        self.assertEqual(result, ["Example"])
        button.state(["disabled"])
        button.invoke()
        self.assertEqual(result, ["Example"])
        self.assertEqual(self.style.lookup("Primary.TButton", "background"), TOKENS.primary)
        self.assertEqual(self.style.lookup("Danger.TButton", "foreground"), TOKENS.destructive)
        self.assertEqual(self.style.lookup("TEntry", "bordercolor", ("focus",)), TOKENS.focus)
        self.assertEqual(self.style.lookup("Treeview", "background", ("selected",)), TOKENS.selected)

    def test_popup_actions_and_reinitialization_remain_native(self):
        result = []
        menu = library_menu(self.root)
        menu.add_command(label="Sort", command=lambda: result.append("sort"))
        menu.invoke(0)
        self.assertEqual(result, ["sort"])
        self.assertEqual(int(menu.cget("tearoff")), 0)
        if self.root.tk.call("tk", "windowingsystem") != "aqua":
            self.assertEqual(str(menu.cget("background")), TOKENS.surface)
        initial_poster_layout = self.style.layout("Poster.TButton")
        configure_library_style(self.style)
        self.assertEqual(self.style.layout("Poster.TButton"), initial_poster_layout)
        self.assertTrue(all(name == "null" for name, _ in self.style.layout("Library.TNotebook.Tab")))
