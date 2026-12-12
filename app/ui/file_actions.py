"""Native confirmation dialogs for physical file operations."""
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from app.application.rename_file import plan_rename, apply_rename
from app.ui import dialog_style as ui


def _confirm(parent, title, description, items, action):
    panel, close = ui.dialog(parent, title, minsize=(525, 235))
    body = ui.frame(panel, padding=20)
    body.pack(fill="both", expand=True)
    ui.header(body, title, description, wrap=465).pack(fill="x", pady=(0, 14))
    for label, value in items:
        ui.label(body, kind="Section", text=label).pack(anchor="w")
        ui.label(body, kind="Hint", text=value, wraplength=465, justify="left").pack(anchor="w", pady=(2, 9))
    footer, bar = ui.footer(body)
    footer.pack(fill="x", pady=(5, 0))
    confirmed = False

    def accept():
        nonlocal confirmed
        confirmed = True
        close()

    confirm_button = ui.button(bar, text=action, command=accept, primary=True)
    confirm_button.pack(side="right")
    cancel = ui.button(bar, text="Cancel", command=close)
    cancel.pack(side="right", padx=(0, 8))
    ui.focus_when_ready(panel, cancel)
    parent.wait_window(panel)
    return confirmed


def _rename_stem(parent, name, suffix):
    panel, close = ui.dialog(parent, "Rename file", minsize=(500, 200))
    body = ui.frame(panel, padding=20)
    body.pack(fill="both", expand=True)
    ui.header(body, "Rename file", "Preview the new name before changing the file on disk.",
              wrap=445).pack(fill="x", pady=(0, 14))
    ui.label(body, kind="Section", text=f"New name without {suffix or 'an extension'}").pack(anchor="w", pady=(0, 5))
    value = tk.StringVar(master=panel, value=name)
    entry = ttk.Entry(body, textvariable=value, style="Dialog.TEntry")
    entry.pack(fill="x")
    entry.selection_range(0, "end")
    ui.focus_when_ready(panel, entry)
    footer, bar = ui.footer(body)
    footer.pack(fill="x", pady=(15, 0))
    result = None

    def preview(_=None):
        nonlocal result
        result = value.get()
        close()
        return "break"

    ui.button(bar, text="Preview rename", command=preview, primary=True).pack(side="right")
    ui.button(bar, text="Cancel", command=close).pack(side="right", padx=(0, 8))
    entry.bind("<Return>", preview)
    parent.wait_window(panel)
    return result


def choose_copy_folder(parent, entries):
    folder = filedialog.askdirectory(parent=parent, title="Choose a folder on your internal drive", mustexist=True)
    if not folder:
        return None
    if _confirm(parent, "Copy catalog files",
                f"{len(entries)} selected file(s). Originals stay in place; conflicting names are skipped.",
                (("Destination", folder),), "Copy files"):
        return Path(folder)
    return None


def confirm_rename(parent, database, entry):
    drive, relative, *_ = entry
    old = Path(relative)
    stem = _rename_stem(parent, old.stem, old.suffix)
    if stem is None:
        return None
    try:
        plan = plan_rename(database, drive, relative, stem)
        if not _confirm(parent, "Confirm rename", f"This changes the actual file name on {drive}.",
                        (("Current path", str(plan.source)), ("New path", str(plan.destination))), "Rename file"):
            return None
        return apply_rename(database, plan)
    except (OSError, ValueError, sqlite3.Error) as error:
        messagebox.showerror("Unable to rename file", str(error), parent=parent)
        return None
