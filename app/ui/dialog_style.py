"""Shared styling and keyboard conventions for catalog dialogs."""
import tkinter as tk
from tkinter import font, ttk

from app.ui.library_components import TOKENS

SURFACE = TOKENS.surface
INK = TOKENS.ink
MUTED = TOKENS.hint
OUTLINE = TOKENS.border
FOCUS = TOKENS.focus
SELECTED = TOKENS.selected
SUBTLE = TOKENS.muted_surface
HOVER = TOKENS.hover


def _styles(parent):
    style = ttk.Style(parent)
    family = font.nametofont("TkDefaultFont", root=parent).actual("family")
    style.configure("Dialog.TFrame", background=SURFACE)
    style.configure("Dialog.TLabel", background=SURFACE, foreground=INK)
    style.configure("Dialog.Hint.TLabel", background=SURFACE, foreground=MUTED)
    style.configure("Dialog.Title.TLabel", background=SURFACE, foreground=INK,
                    font=(family, 17, "bold"))
    style.configure("Dialog.Section.TLabel", background=SURFACE, foreground=INK,
                    font=(family, 10, "bold"))
    style.configure("Dialog.TSeparator", background=OUTLINE)
    style.configure("Dialog.TCheckbutton", background=SURFACE, foreground=INK, padding=(0, 5))
    for widget in ("TEntry", "TCombobox"):
        name = f"Dialog.{widget}"
        style.configure(name, fieldbackground=SURFACE, background=SURFACE, foreground=INK,
                        bordercolor=OUTLINE, lightcolor=SURFACE, darkcolor=SURFACE,
                        padding=(7, 6), arrowsize=12, arrowcolor=MUTED)
        style.map(name, fieldbackground=[("disabled", HOVER), ("readonly", SURFACE)],
                  bordercolor=[("focus", FOCUS)], selectforeground=[("readonly", INK)],
                  selectbackground=[("readonly", SELECTED)])
    style.configure("Dialog.TNotebook", background=SURFACE, borderwidth=1, bordercolor=OUTLINE,
                    lightcolor=OUTLINE, darkcolor=OUTLINE)
    style.configure("Dialog.TNotebook.Tab", background=HOVER, foreground=MUTED,
                    bordercolor=OUTLINE, padding=(12, 7), focuscolor=FOCUS)
    style.map("Dialog.TNotebook.Tab", background=[("selected", SURFACE)],
              foreground=[("selected", INK)], bordercolor=[("focus", FOCUS)])
    style.configure("Dialog.Treeview", background=SURFACE, fieldbackground=SURFACE, foreground=INK,
                    rowheight=28, bordercolor=OUTLINE, lightcolor=OUTLINE, darkcolor=OUTLINE)
    style.configure("Dialog.Treeview.Heading", background=SUBTLE, foreground=MUTED,
                    bordercolor=OUTLINE, padding=(8, 5), relief="flat")
    style.map("Dialog.Treeview", background=[("selected", SELECTED)], foreground=[("selected", INK)],
              bordercolor=[("focus", FOCUS)])


def dialog(parent, title, *, geometry=None, minsize=None):
    _styles(parent)
    panel = tk.Toplevel(parent, background=SURFACE)
    panel.title(title)
    panel.transient(parent)
    previous_grab = panel.grab_current()
    panel.grab_set()

    def close():
        panel.destroy()
        if previous_grab is not None and previous_grab.winfo_exists():
            previous_grab.grab_set()

    def escape(_):
        close()
        return "break"

    panel.protocol("WM_DELETE_WINDOW", close)
    panel.bind("<Escape>", escape)
    if geometry:
        panel.geometry(geometry)
    if minsize:
        panel.minsize(*minsize)
    return panel, close


def label(parent, *, kind="", **kwargs):
    return ttk.Label(parent, style=f"Dialog.{kind + '.' if kind else ''}TLabel", **kwargs)


def frame(parent, **kwargs):
    return ttk.Frame(parent, style="Dialog.TFrame", **kwargs)


def header(parent, title, description="", *, wrap=520):
    block = frame(parent)
    label(block, kind="Title", text=title).pack(anchor="w")
    if description:
        label(block, kind="Hint", text=description, wraplength=wrap, justify="left").pack(anchor="w", pady=(5, 0))
    return block


def footer(parent):
    block = frame(parent)
    ttk.Separator(block, style="Dialog.TSeparator").pack(fill="x", pady=(0, 12))
    bar = frame(block)
    bar.pack(fill="x")
    return block, bar


def button(parent, *, primary=False, **kwargs):
    return ttk.Button(parent, style="Primary.TButton" if primary else "TButton", **kwargs)


def textbox(parent, **kwargs):
    return tk.Text(parent, background=SURFACE, foreground=INK, selectbackground=SELECTED,
                   selectforeground=INK, insertbackground=INK, highlightbackground=OUTLINE,
                   highlightcolor=FOCUS, highlightthickness=1, borderwidth=0, relief="flat",
                   font="TkDefaultFont", padx=9, pady=7, **kwargs)


def focus_when_ready(panel, widget):
    panel.after_idle(lambda: widget.focus_set() if widget.winfo_exists() else None)


def tab_through_text(widget):
    """Dialog summary/overview fields use Tab for traversal, not indentation."""
    def next_focus(event, reverse=False):
        target = event.widget.tk_focusPrev() if reverse else event.widget.tk_focusNext()
        if target:
            target.focus_set()
        return "break"

    widget.bind("<Tab>", next_focus)
    widget.bind("<Shift-Tab>", lambda event: next_focus(event, True))
    widget.bind("<ISO_Left_Tab>", lambda event: next_focus(event, True))
