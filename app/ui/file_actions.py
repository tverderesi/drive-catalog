"""Native confirmation dialogs for physical file operations."""
from pathlib import Path
import sqlite3
from tkinter import filedialog, messagebox, simpledialog

from app.application.rename_file import plan_rename, apply_rename


def choose_copy_folder(parent, entries):
    folder = filedialog.askdirectory(parent=parent, title="Choose a folder on your internal drive", mustexist=True)
    if not folder:
        return None
    if messagebox.askokcancel(
        "Copy catalog files",
        f"Copy {len(entries)} selected file(s) into this folder?\n\n{folder}\n\n"
        "Originals stay in place. Files with conflicting names will be skipped.",
        parent=parent,
    ):
        return Path(folder)
    return None


def confirm_rename(parent, database, entry):
    drive, relative, *_ = entry
    old = Path(relative)
    stem = simpledialog.askstring("Rename file", f"New name without {old.suffix or 'an extension'}:",
                                  initialvalue=old.stem, parent=parent)
    if stem is None:
        return None
    try:
        plan = plan_rename(database, drive, relative, stem)
        if not messagebox.askokcancel("Rename actual file",
                                     f"{drive}\n\nFrom: {plan.source}\nTo: {plan.destination}",
                                     parent=parent):
            return None
        return apply_rename(database, plan)
    except (OSError, ValueError, sqlite3.Error) as error:
        messagebox.showerror("Unable to rename file", str(error), parent=parent)
        return None
