"""Catalog-only metadata editor dialog."""
import tkinter as tk
from tkinter import ttk, messagebox
from app.domain.metadata import EDITABLE_TAGS, visible_metadata
from app.domain.classification import LIBRARY_CATEGORIES


def edit_metadata(parent, label, relative, category, fields, save):
    panel = tk.Toplevel(parent)
    panel.title('Edit metadata')
    panel.transient(parent)
    panel.grab_set()
    panel.resizable(True, False)
    frame = ttk.Frame(panel, padding=18)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='Edit catalog metadata', font=('TkDefaultFont', 16, 'bold')).grid(row=0, column=0, columnspan=2, sticky='w')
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
        try:
            if changed:
                save(changed)
        except Exception as error:
            messagebox.showerror('Unable to save metadata', str(error), parent=panel)
            return
        panel.destroy()

    ttk.Button(buttons, text='Cancel', command=panel.destroy).pack(side='right')
    ttk.Button(buttons, text='Save changes', command=commit).pack(side='right', padx=8)
    panel.bind('<Escape>', lambda _: panel.destroy())
