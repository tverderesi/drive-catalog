"""Catalog-only metadata editor dialog."""
from gettext import gettext as _
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from app.domain.manual_media import KEEP
from app.domain.media_tags import technical_tags
from app.ui.manual_show_editor import ArtworkEditor
from app.ui import dialog_style as ui
from app.domain.metadata import BULK_TAGS, EDITABLE_TAGS, visible_metadata
from app.domain.classification import LIBRARY_CATEGORIES


def edit_metadata(parent, label, relative, category, fields, save, *, artwork=None):
    panel, close = ui.dialog(parent, "File Info", geometry="640x710", minsize=(570, 680))
    body = ui.frame(panel, padding=20)
    body.pack(fill="both", expand=True)
    ui.header(body, "File Info", f"{label} / {relative}").pack(fill="x", pady=(0, 15))
    footer, buttons = ui.footer(body)
    footer.pack(side="bottom", fill="x", pady=(14, 0))
    tabs = ttk.Notebook(body, style="Dialog.TNotebook")
    tabs.pack(fill="both", expand=True)
    tabs.enable_traversal()
    frame = ui.frame(tabs, padding=12)
    tabs.add(frame, text="Catalog metadata")
    technical = ui.frame(tabs, padding=12)
    tabs.add(technical, text="Technical details")
    ui.label(technical, text="Read-only file details", kind="Section").pack(anchor="w")
    ui.label(technical, text="File stream values come from the scan. Filename hints are not verified.",
              wraplength=460).pack(anchor="w", pady=(4, 10))
    tags = technical_tags(relative, fields)
    if tags:
        table = ttk.Treeview(technical, columns=("tag", "source"), show="headings", selectmode="none",
                             height=min(len(tags), 10), style="Dialog.Treeview")
        table.heading("tag", text="Technical value")
        table.heading("source", text="Source")
        table.column("tag", width=235)
        table.column("source", width=150)
        table.pack(fill="x")
        for tag in tags:
            table.insert("", "end", values=(tag.label, tag.source))
    else:
        ui.label(technical, text="No technical tags found. Rescan with FFmpeg tools installed.",
                  wraplength=410).pack(anchor="w")
    extras = ui.frame(tabs, padding=12)
    tabs.add(extras, text="Cover and overview")
    artwork_editor = ArtworkEditor(extras, existing=artwork)
    artwork_editor.pack(fill="x")
    ui.label(extras, text="Overview").pack(anchor="w", pady=(8, 3))
    overview = ui.textbox(extras, width=45, height=5, wrap="word")
    ui.tab_through_text(overview)
    overview.insert("1.0", str(fields.get("Overview", "")))
    overview.pack(fill="both", expand=True)
    ui.label(frame, kind="Hint", text="Changes stay in Drive Catalog and survive rescans. The original file is not modified.",
             wraplength=515, justify="left").grid(row=0, columnspan=2, sticky="w", pady=(0, 12))
    initial = visible_metadata(relative, fields, category)
    variables = {}
    for index, tag in enumerate(EDITABLE_TAGS, start=1):
        ui.label(frame, text='TV show' if tag == 'Show' else tag).grid(row=index, column=0, sticky='w', pady=3, padx=(0, 18))
        variable = tk.StringVar(value=str(initial.get(tag, '')))
        variables[tag] = variable
        widget = (ttk.Combobox(frame, textvariable=variable, values=LIBRARY_CATEGORIES[1:],
                               state="readonly", width=34, style="Dialog.TCombobox") if tag == "Category"
                  else ttk.Entry(frame, textvariable=variable, width=35, style="Dialog.TEntry"))
        if index == 1:
            ui.focus_when_ready(panel, widget)
        widget.grid(row=index, column=1, sticky='ew', pady=2)
    frame.columnconfigure(1, weight=1)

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
        close()

    ui.button(buttons, text='Cancel', command=close).pack(side='right')
    ui.button(buttons, text='Save changes', command=commit, primary=True).pack(side='right', padx=8)
    return panel


def edit_metadata_batch(parent, count, tv_only, save):
    panel, close = ui.dialog(parent, f"File Info / {count} files", minsize=(500, 315))
    frame = ui.frame(panel, padding=20)
    frame.pack(fill="both", expand=True)
    ui.header(frame, f"Edit {count} catalog entries",
              "Check only the fields to change. A checked blank value clears that field. Original files are not changed.",
              wrap=440).grid(row=0, columnspan=2, sticky="ew", pady=(0, 14))
    frame.columnconfigure(1, weight=1)
    categories = LIBRARY_CATEGORIES[1:]
    ui.label(frame, text=_("Media type")).grid(row=1, column=0, sticky="w", padx=(0, 9), pady=3)
    category = ttk.Combobox(frame, values=(_("Leave unchanged"), *map(_, categories)),
                            state="readonly", width=36, style="Dialog.TCombobox")
    category.current(0)
    category.grid(row=1, column=1, sticky="ew", pady=3)
    ui.focus_when_ready(panel, category)
    controls = {}
    fields = (name for name in BULK_TAGS if name != "Category" and (name != "Show" or tv_only))
    for index, field in enumerate(fields, start=2):
        enabled = tk.BooleanVar()
        value = tk.StringVar()
        entry = ttk.Entry(frame, textvariable=value, state="disabled", width=36, style="Dialog.TEntry")
        controls[field] = (enabled, value)
        option = ttk.Checkbutton(frame, text="Show name" if field == "Show" else field, variable=enabled,
                                 style="Dialog.TCheckbutton",
                                 command=lambda e=enabled, w=entry: w.configure(state="normal" if e.get() else "disabled"))
        option.grid(row=index, column=0, sticky="w", padx=(0, 9), pady=3)
        entry.grid(row=index, column=1, sticky="ew", pady=3)

    def commit():
        updates = {name: value.get().strip() for name, (enabled, value) in controls.items() if enabled.get()}
        category_index = category.current()
        if category_index > 0:
            updates["Category"] = categories[category_index - 1]
        if not updates:
            messagebox.showinfo("Nothing selected", _("Choose a media type or check a field to edit."), parent=panel)
            return
        try:
            save(updates)
        except (OSError, ValueError, sqlite3.Error) as error:
            messagebox.showerror("Unable to save metadata", str(error), parent=panel)
            return
        close()

    footer, buttons = ui.footer(frame)
    footer.grid(row=8, columnspan=2, sticky="ew", pady=(12, 0))
    ui.button(buttons, text="Cancel", command=close).pack(side="right")
    ui.button(buttons, text=f"Save to {count} files", command=commit, primary=True).pack(side="right", padx=6)
    return panel
