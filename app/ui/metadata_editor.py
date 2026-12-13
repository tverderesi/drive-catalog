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


def _show_technical(technical, relative, fields):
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
    _show_technical(technical, relative, fields)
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


def _add_selected_file_tabs(body, tabs, files, load_details):
    picker_row = ui.frame(body)
    picker_row.pack(fill="x", pady=(0, 12), before=tabs)
    ui.label(picker_row, text=_("Inspect file")).pack(side="left", padx=(0, 10))
    picker = ttk.Combobox(picker_row, state="readonly", style="Dialog.TCombobox",
                          values=tuple(f"{drive} / {path}" for drive, path, *_ in files))
    picker.pack(side="left", fill="x", expand=True)
    metadata, technical, extras = (ui.frame(tabs, padding=12) for _pane in range(3))
    for pane, name in ((metadata, _("File metadata")), (technical, _("Technical details")),
                       (extras, _("Cover and overview"))):
        tabs.add(pane, text=name)

    def show_file(_event=None):
        index = picker.current()
        if index < 0:
            return
        drive, relative, category, *_ = files[index]
        for pane in (metadata, technical, extras):
            for child in pane.winfo_children():
                child.destroy()
        try:
            fields, artwork = load_details(drive, relative)
        except (OSError, ValueError, sqlite3.Error):
            for pane in (metadata, technical, extras):
                ui.label(pane, text=_("This catalog entry is no longer available.")).pack(anchor="w")
            return
        values = visible_metadata(relative, fields, category)
        data = ui.textbox(metadata, wrap="word", width=56, height=16)
        data.pack(fill="both", expand=True)
        for tag in EDITABLE_TAGS:
            label = _("TV show") if tag == "Show" else _(tag)
            data.insert("end", f"{label}: {values.get(tag) or '—'}\n")
        data.configure(state="disabled")
        ui.tab_through_text(data)
        _show_technical(technical, relative, fields)
        ui.label(extras, text=_("Cover artwork"), kind="Section").pack(anchor="w")
        image_view = ui.label(extras, text=_("No saved cover"))
        image_view.pack(anchor="w", pady=(4, 8))
        if artwork:
            try:
                image = tk.PhotoImage(master=extras, data=artwork, format="png")
                factor = max(1, (max(image.width(), image.height()) + 119) // 120)
                image_view.image = image.subsample(factor)
                image_view.configure(image=image_view.image, text="")
            except tk.TclError:
                image_view.configure(text=_("Saved cover could not be displayed"))
        ui.label(extras, text=_("Overview"), kind="Section").pack(anchor="w")
        overview = ui.textbox(extras, wrap="word", width=56, height=7)
        overview.insert("1.0", str(fields.get("Overview") or _("No saved overview")))
        overview.configure(state="disabled")
        ui.tab_through_text(overview)
        overview.pack(fill="both", expand=True, pady=(4, 0))

    picker.current(0)
    picker.bind("<<ComboboxSelected>>", show_file)
    show_file()


def edit_metadata_batch(parent, count, tv_only, save, *, files=(), load_details=None):
    panel, close = ui.dialog(parent, f"File Info / {count} files", geometry="680x620", minsize=(550, 510))
    body = ui.frame(panel, padding=20)
    body.pack(fill="both", expand=True)
    ui.header(body, _("File Info"), _("%d selected files") % count).pack(fill="x", pady=(0, 12))
    footer, buttons = ui.footer(body)
    footer.pack(side="bottom", fill="x", pady=(12, 0))
    tabs = ttk.Notebook(body, style="Dialog.TNotebook")
    tabs.pack(fill="both", expand=True)
    tabs.enable_traversal()
    frame = ui.frame(tabs, padding=12)
    tabs.add(frame, text=_("Bulk edits"))
    if files:
        _add_selected_file_tabs(body, tabs, files, load_details)
    ui.label(frame, kind="Hint", text=_("Only selected fields change. A checked blank value clears that field. Original files are not changed."),
             wraplength=440).grid(row=0, columnspan=2, sticky="w", pady=(0, 12))
    if len({file[2] for file in files}) > 1:
        ui.label(frame, kind="Hint", text=_("Current media types: Mixed")).grid(
            row=len(BULK_TAGS) + 2, columnspan=2, sticky="w", pady=(8, 0))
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

    ui.button(buttons, text="Cancel", command=close).pack(side="right")
    ui.button(buttons, text=f"Save to {count} files", command=commit, primary=True).pack(side="right", padx=6)
    return panel
