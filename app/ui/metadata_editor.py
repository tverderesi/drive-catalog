"""Catalog-only metadata editor dialog."""
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from app.domain.manual_media import KEEP
from app.domain.media_tags import technical_tags
from app.ui.manual_show_editor import ArtworkEditor
from app.domain.metadata import BULK_TAGS, EDITABLE_TAGS, visible_metadata
from app.domain.classification import LIBRARY_CATEGORIES


def edit_metadata(parent, label, relative, category, fields, save, *, artwork=None):
    panel = tk.Toplevel(parent)
    panel.title('File Info')
    panel.transient(parent)
    panel.grab_set()
    panel.resizable(True, False)
    tabs = ttk.Notebook(panel)
    tabs.pack(fill='both', expand=True, padx=10, pady=10)
    frame = ttk.Frame(tabs, padding=12)
    tabs.add(frame, text="Catalog metadata")
    technical = ttk.Frame(tabs, padding=12)
    tabs.add(technical, text="Technical details")
    ttk.Label(technical, text="Read-only file details", style="Inspector.Title.TLabel").pack(anchor="w")
    ttk.Label(technical, text="File stream values come from the scan. Filename hints are not verified.",
              wraplength=460).pack(anchor="w", pady=(4, 10))
    tags = technical_tags(relative, fields)
    if tags:
        table = ttk.Treeview(technical, columns=("tag", "source"), show="headings", selectmode="none",
                             height=min(len(tags), 10), style="Library.Treeview")
        table.heading("tag", text="Technical value")
        table.heading("source", text="Source")
        table.column("tag", width=235)
        table.column("source", width=150)
        table.pack(fill="x")
        for tag in tags:
            table.insert("", "end", values=(tag.label, tag.source))
    else:
        ttk.Label(technical, text="No technical tags found. Rescan with FFmpeg tools installed.",
                  wraplength=410).pack(anchor="w")
    ttk.Button(technical, text="Close File Info", command=panel.destroy).pack(anchor="e", pady=(14, 0))
    extras = ttk.Frame(tabs, padding=12)
    tabs.add(extras, text="Cover and overview")
    artwork_editor = ArtworkEditor(extras, existing=artwork)
    artwork_editor.pack(fill="x")
    ttk.Label(extras, text="Overview").pack(anchor="w", pady=(8, 3))
    overview = tk.Text(extras, width=45, height=5, wrap="word")
    overview.insert("1.0", str(fields.get("Overview", "")))
    overview.pack(fill="both", expand=True)
    ttk.Button(extras, text="Save changes", command=lambda: commit()).pack(anchor="e", pady=(10, 0))
    ttk.Label(frame, text='File Info', font=('TkDefaultFont', 16, 'bold')).grid(row=0, column=0, columnspan=2, sticky='w')
    ttk.Label(frame, text=f'{label} / {relative}', wraplength=550).grid(row=1, column=0, columnspan=2, sticky='w', pady=(4, 8))
    ttk.Label(frame, text='Changes are saved in Drive Catalog, not written into the original media file. They survive rescans.', wraplength=550).grid(row=2, column=0, columnspan=2, sticky='w', pady=(0, 12))
    initial = visible_metadata(relative, fields, category)
    variables = {}
    for index, tag in enumerate(EDITABLE_TAGS, start=3):
        ttk.Label(frame, text='TV show' if tag == 'Show' else tag).grid(row=index, column=0, sticky='w', pady=3, padx=(0, 18))
        variable = tk.StringVar(value=str(initial.get(tag, '')))
        variables[tag] = variable
        widget = ttk.Combobox(frame, textvariable=variable, values=LIBRARY_CATEGORIES[1:], state='readonly', width=40) if tag == 'Category' else ttk.Entry(frame, textvariable=variable, width=42)
        widget.grid(row=index, column=1, sticky='ew', pady=3)
    frame.columnconfigure(1, weight=1)
    buttons = ttk.Frame(frame)
    buttons.grid(row=3 + len(EDITABLE_TAGS), column=0, columnspan=2, sticky='e', pady=(12, 0))

    def commit():
        changed = {tag: variable.get().strip() for tag, variable in variables.items()
                   if variable.get().strip() != str(initial.get(tag, ''))}
        new_overview = overview.get("1.0", "end-1c").strip()
        if new_overview != str(fields.get("Overview", "")):
            changed["Overview"] = new_overview
        try:
            if changed or artwork_editor.action is not KEEP:
                save(changed, artwork_editor.action)
        except Exception as error:
            messagebox.showerror('Unable to save metadata', str(error), parent=panel)
            return
        panel.destroy()

    ttk.Button(buttons, text='Cancel', command=panel.destroy).pack(side='right')
    ttk.Button(buttons, text='Save changes', command=commit).pack(side='right', padx=8)
    panel.bind('<Escape>', lambda _: panel.destroy())


def edit_metadata_batch(parent, count, tv_only, save):
    panel = tk.Toplevel(parent)
    panel.title(f"File Info / {count} files")
    panel.transient(parent)
    panel.grab_set()
    frame = ttk.Frame(panel, padding=16)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text=f"Edit {count} catalog entries").grid(row=0, columnspan=2, sticky="w")
    ttk.Label(frame, text="Check only the fields to change. A checked blank value clears that field. Original files are not changed.",
              wraplength=410).grid(row=1, columnspan=2, sticky="w", pady=(5, 12))
    controls = {}
    for index, field in enumerate((name for name in BULK_TAGS if name != "Show" or tv_only), start=2):
        enabled = tk.BooleanVar()
        value = tk.StringVar()
        entry = ttk.Entry(frame, textvariable=value, state="disabled", width=36)
        controls[field] = (enabled, value)
        ttk.Checkbutton(frame, text="Show name" if field == "Show" else field, variable=enabled,
                        command=lambda e=enabled, w=entry: w.configure(state="normal" if e.get() else "disabled")
                        ).grid(row=index, column=0, sticky="w", padx=(0, 9), pady=3)
        entry.grid(row=index, column=1, sticky="ew", pady=3)

    def commit():
        updates = {name: value.get().strip() for name, (enabled, value) in controls.items() if enabled.get()}
        if not updates:
            messagebox.showinfo("Nothing selected", "Check a field to edit.", parent=panel)
            return
        try:
            save(updates)
        except (OSError, ValueError, sqlite3.Error) as error:
            messagebox.showerror("Unable to save metadata", str(error), parent=panel)
            return
        panel.destroy()

    buttons = ttk.Frame(frame)
    buttons.grid(row=8, columnspan=2, sticky="e", pady=(12, 0))
    ttk.Button(buttons, text="Cancel", command=panel.destroy).pack(side="right")
    ttk.Button(buttons, text=f"Save to {count} files", command=commit).pack(side="right", padx=6)
    panel.bind("<Escape>", lambda _: panel.destroy())
