"""Opt-in preferences for the library presentation, not catalog data."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import tkinter as tk
from tkinter import messagebox, ttk

from app.domain.cover_library import SORT_KEYS


@dataclass(frozen=True)
class LibraryPreferences:
    view: str = "Covers"
    sort: str = "Title"
    generated_covers: bool = True


def read_preferences(path):
    try:
        with path.open(encoding="utf-8") as stream:
            text = stream.read(8193)
        data = json.loads(text) if len(text) <= 8192 else {}
    except (OSError, ValueError):
        return LibraryPreferences()
    if not isinstance(data, dict):
        return LibraryPreferences()
    default = LibraryPreferences()
    return LibraryPreferences(
        view=data["view"] if data.get("view") in ("Covers", "List") else default.view,
        sort=data["sort"] if data.get("sort") in SORT_KEYS else default.sort,
        generated_covers=data["generated_covers"] if type(data.get("generated_covers")) is bool else default.generated_covers,
    )


def save_preferences(path, preferences):
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(asdict(preferences), stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def open_preferences(parent, settings, on_save, credentials=None, on_credential_change=lambda _: None,
                     on_ai_settings=None):
    panel = tk.Toplevel(parent)
    panel.title("Drive Catalog Preferences")
    panel.transient(parent)
    panel.grab_set()
    panel.resizable(False, False)
    notebook = ttk.Notebook(panel)
    notebook.pack(fill="both", expand=True)
    frame = ttk.Frame(notebook, padding=18, style="Inspector.TFrame")
    notebook.add(frame, text="Library")
    if credentials is not None:
        from app.ui.connections_preferences import add_connections_tab

        connections = add_connections_tab(notebook, credentials, on_credential_change)
        if on_ai_settings is not None:
            ttk.Button(connections, text="Ask Catalog AI settings…",
                       command=lambda: on_ai_settings(panel)).pack(anchor="w", pady=(8, 0))
    ttk.Label(frame, text="Library Preferences", style="Inspector.Title.TLabel").grid(row=0, columnspan=2, sticky="w")
    ttk.Label(frame, text="These settings affect only how the library is displayed.",
              style="Inspector.Hint.TLabel").grid(row=1, columnspan=2, sticky="w", pady=(5, 12))
    view = tk.StringVar(master=panel, value=settings.view)
    sort = tk.StringVar(master=panel, value=settings.sort)
    generated = tk.BooleanVar(master=panel, value=settings.generated_covers)
    for row, (label, variable, values) in enumerate((("Default view", view, ("Covers", "List")),
                                                      ("Default sort", sort, SORT_KEYS)), start=2):
        ttk.Label(frame, text=label, style="Inspector.TLabel").grid(row=row, column=0, sticky="w")
        ttk.Combobox(frame, textvariable=variable, values=values, state="readonly").grid(
            row=row, column=1, sticky="ew", padx=(12, 0), pady=4)
    ttk.Checkbutton(frame, text="Generate geometric art if no artwork is cached", variable=generated).grid(
        row=4, columnspan=2, sticky="w", pady=(6, 4))

    def save():
        try:
            on_save(LibraryPreferences(view.get(), sort.get(), generated.get()))
        except OSError:
            messagebox.showerror("Preferences not saved", "Drive Catalog could not write preferences.",
                                 parent=panel)
            return
        panel.destroy()

    actions = ttk.Frame(frame, style="Inspector.TFrame")
    actions.grid(row=5, columnspan=2, sticky="e", pady=(14, 0))
    ttk.Button(actions, text="Cancel", command=panel.destroy).pack(side="right")
    ttk.Button(actions, text="Apply", command=save).pack(side="right", padx=7)
    panel.bind("<Escape>", lambda _: panel.destroy())
    return panel
