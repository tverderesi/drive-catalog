"""Presentation styles for the classic desktop library."""
from tkinter import font

BACKGROUND = "#f6f8fb"
SIDEBAR = "#eef4fb"
PANEL = "#f8fafd"
INK = "#182331"
MUTED = "#536b85"
BLUE = "#205db5"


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
    style.configure("Library.Horizontal.TSeparator", background="#dbe5f0")
    style.configure("Library.TPanedwindow", background="#e1e9f2")
    style.configure("Sash", sashthickness=4)
    style.configure("Vertical.TScrollbar", background="#e2eaf6", troughcolor="#f6f9fd",
                    bordercolor="#e2eaf6", lightcolor="#e2eaf6", darkcolor="#e2eaf6", arrowsize=9)
    style.configure("Library.Search.TEntry", fieldbackground="#ffffff", foreground=INK,
                    bordercolor="#dadee9", lightcolor="#ffffff", darkcolor="#ffffff", padding=(8, 5))
    style.configure("Gallery.TFrame", background="#ffffff")
    style.configure("Gallery.TLabel", background="#ffffff", foreground=MUTED, font=(family, 10))
    style.configure("Gallery.Title.TLabel", background="#ffffff", foreground=INK, font=(family, 25, "bold"))
    style.configure("GtkStrip.TFrame", background="#eef3fa")
    style.layout("Library.TNotebook.Tab", [])
    style.configure("Library.TNotebook", background="#ffffff", borderwidth=0, padding=0,
                    lightcolor="#ffffff", darkcolor="#ffffff", bordercolor="#ffffff", relief="flat")
    style.configure("Library.Tool.TButton", background="#f3f7fc", foreground="#315d8d",
                    borderwidth=0, padding=(8, 5), relief="flat")
    style.map("Library.Tool.TButton", background=[("active", "#e3eefb"), ("pressed", "#d3e5fb")])
    style.configure("Library.Menu.TMenubutton", background="#ffffff", foreground=INK,
                    borderwidth=1, padding=(8, 5), relief="flat", lightcolor="#dbe5f1", darkcolor="#dbe5f1")
    style.configure("TNotebook", background=BACKGROUND, borderwidth=1)
    style.configure("TNotebook.Tab", padding=(11, 5), foreground=INK, background="#e0e5ec")
    style.map("TNotebook.Tab", background=[("selected", PANEL)])
    style.configure("TButton", padding=(7, 4))
    style.configure("TRadiobutton", background=PANEL, foreground=INK)
    style.configure("TCheckbutton", background=PANEL, foreground=INK)
    for name, color in (("Library", BACKGROUND), ("Source", SIDEBAR), ("Inspector", PANEL), ("Show", "#e8f0fc")):
        style.configure(f"{name}.TFrame", background=color)
        style.configure(f"{name}.TLabel", background=color, foreground=INK)
        style.configure(f"{name}.Hint.TLabel", background=color, foreground=MUTED)
        style.configure(f"{name}.Caption.TLabel", background=color, foreground=MUTED,
                        font=(family, 9, "bold"))
    style.configure("Library.Title.TLabel", background=BACKGROUND, foreground=INK,
                    font=(family, 13, "bold"))
    style.configure("Library.Section.TLabel", background=BACKGROUND, foreground=INK,
                    font=(family, 13, "bold"))
    style.configure("Show.Title.TLabel", background="#e8f0fc", foreground=INK, font=(family, 17, "bold"))
    style.configure("Inspector.Title.TLabel", background=PANEL, foreground=INK,
                    font=(family, 14, "bold"))
    style.configure("Source.Treeview", background=SIDEBAR, fieldbackground=SIDEBAR,
                    foreground=INK, borderwidth=0, bordercolor=SIDEBAR, lightcolor=SIDEBAR, darkcolor=SIDEBAR, rowheight=31, padding=0)
    style.configure("Library.Treeview", background="white", fieldbackground="white",
                    foreground=INK, rowheight=24)
    style.configure("Library.Treeview.Heading", background="#e7ebf0", foreground=INK,
                    padding=(6, 4), relief="flat")
    style.map("Source.Treeview", background=[("selected", "#d6e7fc")], foreground=[("selected", "#1c5597")])
    style.configure("Episode.Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=INK, rowheight=42, borderwidth=0, bordercolor=PANEL, lightcolor=PANEL, darkcolor=PANEL, padding=0)
    style.configure("Episode.Treeview.Heading", background=PANEL, foreground=MUTED, borderwidth=0)
    style.map("Episode.Treeview", background=[("selected", "#e3efff")], foreground=[("selected", "#154d89")])
    for name in ("Library.Treeview",):
        style.map(name, background=[("selected", BLUE)], foreground=[("selected", "white")])
    for stem, color in (("Poster", "#ffffff"), ("ActivePoster", "#e8f1ff")):
        style.configure(f"{stem}.TFrame", background=color, relief="flat", borderwidth=0)
        style.configure(f"{stem}.TButton", background=color, foreground=INK,
                        padding=0, borderwidth=0, font=(family, 10), relief="flat")
        style.map(f"{stem}.TButton", background=[("active", color), ("pressed", color)])
        style.configure(f"{stem}.Title.TLabel", background=color, foreground="#203248", font=(family, 10, "bold"))
        style.configure(f"{stem}.Hint.TLabel", background=color, foreground=MUTED, font=(family, 9))
    style.configure("PosterFooter.TFrame", background="#ffffff")
    style.configure("PosterFooter.TLabel", background="#ffffff", foreground=MUTED, font=(family, 9))
