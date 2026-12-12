"""Presentation styles for the classic desktop library."""
from tkinter import font

BACKGROUND = "#edf2f8"
SIDEBAR = "#e0eaf7"
PANEL = "#f7f9fd"
INK = "#182331"
MUTED = "#4a5a6d"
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
                    font=(family, 19, "bold"))
    style.configure("Library.Section.TLabel", background=BACKGROUND, foreground=INK,
                    font=(family, 13, "bold"))
    style.configure("Show.Title.TLabel", background="#e8f0fc", foreground=INK, font=(family, 17, "bold"))
    style.configure("Inspector.Title.TLabel", background=PANEL, foreground=INK,
                    font=(family, 14, "bold"))
    style.configure("Source.Treeview", background=SIDEBAR, fieldbackground=SIDEBAR,
                    foreground=INK, borderwidth=0, rowheight=22, padding=2)
    style.configure("Library.Treeview", background="white", fieldbackground="white",
                    foreground=INK, rowheight=24)
    style.configure("Library.Treeview.Heading", background="#e7ebf0", foreground=INK,
                    padding=(6, 4), relief="flat")
    for name in ("Source.Treeview", "Library.Treeview"):
        style.map(name, background=[("selected", BLUE)], foreground=[("selected", "white")])
    for name, color in (("Cover", PANEL), ("SelectedCover", "#dfebfd")):
        style.configure(f"{name}.TButton", background=color, foreground=INK,
                        relief="flat", padding=(6, 10), font=(family, 10), borderwidth=1)
        style.map(f"{name}.TButton", background=[("pressed", "#bcd6fc"), ("active", "#e8f0fd")])
