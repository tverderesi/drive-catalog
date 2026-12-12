"""Presentation styles for the classic desktop library."""
from tkinter import font

from app.ui.library_components import TOKENS, configure_primitives, rounded_frame as round_frame

BACKGROUND = "#f6f8fb"
SIDEBAR = "#eef4fb"
PANEL = "#f8fafd"
INK = TOKENS.ink
MUTED = TOKENS.hint
BLUE = TOKENS.primary


def configure_library_style(style):
    # Clam supports the same table and selection colors across Tk platforms.
    style.theme_use("clam")
    default = font.nametofont("TkDefaultFont")
    family = default.actual("family")
    if style.tk.call("tk", "windowingsystem") == "x11":
        families = set(font.families())
        if "DejaVu Sans" in families:
            family = "DejaVu Sans"
            default.configure(family=family, size=10)
    root = style.master._root()
    if not hasattr(root, "_catalog_unstyled_button_layout"):
        root._catalog_unstyled_button_layout = style.layout("TButton")
    poster_button_layout = root._catalog_unstyled_button_layout
    configure_primitives(style, family)
    style.configure("Library.TPanedwindow", background="#e1e9f2")
    style.configure("Sash", sashthickness=4)
    style.configure("Vertical.TScrollbar", background="#e2eaf6", troughcolor="#f6f9fd",
                    bordercolor="#e2eaf6", lightcolor="#e2eaf6", darkcolor="#e2eaf6", arrowsize=9)
    style.configure("SearchBox.TFrame", background="#ffffff")
    style.configure("SearchBox.TLabel", background="#ffffff", foreground=MUTED)
    style.configure("SearchBox.Hint.TLabel", background="#ffffff", foreground=MUTED,
                    font=(family, 8, "bold"))
    style.configure("SketchFooter.TFrame", background="#f5f8fc")
    style.configure("SketchFooter.TLabel", background="#f5f8fc", foreground=MUTED, font=(family, 9))
    style.configure("Shortcut.TLabel", background="#e7eef7", foreground="#38546f",
                    font=(family, 8, "bold"), padding=(5, 3))
    style.configure("Gallery.TFrame", background="#ffffff")
    style.configure("Gallery.TLabel", background="#ffffff", foreground=MUTED, font=(family, 10))
    style.configure("Gallery.Title.TLabel", background="#ffffff", foreground=INK, font=(family, 22, "bold"))
    style.configure("GtkStrip.TFrame", background="#eef3fa")
    style.layout("Library.TNotebook.Tab", [])
    style.configure("Library.TNotebook", background="#ffffff", borderwidth=0, padding=0,
                    lightcolor="#ffffff", darkcolor="#ffffff", bordercolor="#ffffff", relief="flat")
    style.configure("Library.Menu.TMenubutton", borderwidth=1, padding=(8, 5))
    for name, color in (("Library", BACKGROUND), ("Source", SIDEBAR), ("Inspector", PANEL), ("Show", "#e9f1fc")):
        style.configure(f"{name}.TFrame", background=color)
        style.configure(f"{name}.TLabel", background=color, foreground=INK)
        style.configure(f"{name}.Hint.TLabel", background=color, foreground=MUTED)
        style.configure(f"{name}.Caption.TLabel", background=color, foreground=MUTED,
                        font=(family, 9, "bold"))
    style.configure("Library.Title.TLabel", background=BACKGROUND, foreground=INK,
                    font=(family, 13, "bold"))
    style.configure("Library.Section.TLabel", background=BACKGROUND, foreground=INK,
                    font=(family, 13, "bold"))
    style.configure("Show.Title.TLabel", background="#e9f1fc", foreground=INK, font=(family, 16, "bold"))
    style.configure("Inspector.Title.TLabel", background=PANEL, foreground=INK,
                    font=(family, 14, "bold"))
    style.configure("Source.Treeview", background=SIDEBAR, fieldbackground=SIDEBAR,
                    foreground=INK, borderwidth=0, bordercolor=SIDEBAR, lightcolor=SIDEBAR, darkcolor=SIDEBAR, rowheight=39, indent=10, padding=0)
    style.configure("Drive.Source.Treeview", rowheight=37)
    style.configure("Inspector.Season.TCombobox", fieldbackground="#ffffff", background="#ffffff",
                    bordercolor="#dbe5f1", lightcolor="#ffffff", darkcolor="#ffffff",
                    arrowcolor=MUTED, padding=(7, 4), arrowsize=10)
    style.map("Inspector.Season.TCombobox", fieldbackground=[("readonly", "#ffffff")],
              selectbackground=[("readonly", "#ffffff")], selectforeground=[("readonly", INK)])
    style.configure("Library.Treeview", background=TOKENS.surface, fieldbackground=TOKENS.surface,
                    foreground=INK, rowheight=28)
    style.configure("Library.Treeview.Heading", background=TOKENS.muted_surface, foreground=MUTED,
                    padding=(8, 6), relief="flat")
    style.map("Source.Treeview", background=[("selected", "#d4e5fa")], foreground=[("selected", "#1c5597")])
    style.configure("Episode.Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=INK, rowheight=66, borderwidth=0, bordercolor=PANEL, lightcolor=PANEL, darkcolor=PANEL, padding=0)
    style.configure("Episode.Treeview.Heading", background=PANEL, foreground=MUTED, borderwidth=0)
    style.map("Episode.Treeview", background=[("selected", "#e4effe")], foreground=[("selected", "#1c2a3b")])
    for name in ("Library.Treeview",):
        style.map(name, background=[("selected", TOKENS.selected)], foreground=[("selected", INK)])
    for stem, color in (("Poster", "#ffffff"), ("ActivePoster", "#e8f1ff")):
        style.layout(f"{stem}.TButton", poster_button_layout)
        style.configure(f"{stem}.TFrame", background=color, relief="flat", borderwidth=0)
        style.configure(f"{stem}.TButton", background=color, foreground=INK,
                        padding=0, borderwidth=0, font=(family, 10), relief="flat")
        style.map(f"{stem}.TButton", background=[("active", color), ("pressed", color)])
        style.configure(f"{stem}.Title.TLabel", background=color, foreground="#203248", font=(family, 10, "bold"))
        style.configure(f"{stem}.Hint.TLabel", background=color, foreground=MUTED, font=(family, 9))
    style.configure("PosterFooter.TFrame", background="#ffffff")
    style.configure("PosterFooter.TLabel", background="#ffffff", foreground=MUTED, font=(family, 9))
    for name, color, border in (("SearchBox", "#ffffff", "#dbe5f1"), ("Show", "#e9f1fc", None), ("ActivePoster", "#e8f1ff", "#8ab3ec")):
        round_frame(style, name, color, border)
