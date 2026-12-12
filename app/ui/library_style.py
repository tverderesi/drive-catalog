"""Presentation styles for the classic desktop library."""
from io import BytesIO
import tkinter as tk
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
    style.configure("Library.TPanedwindow", background="#e1e9f2")
    style.configure("Sash", sashthickness=4)
    style.configure("Vertical.TScrollbar", background="#e2eaf6", troughcolor="#f6f9fd",
                    bordercolor="#e2eaf6", lightcolor="#e2eaf6", darkcolor="#e2eaf6", arrowsize=9)
    style.configure("SearchBox.TFrame", background="#ffffff")
    style.configure("SearchBox.TLabel", background="#ffffff", foreground=MUTED)
    style.configure("SearchBox.Hint.TLabel", background="#ffffff", foreground=MUTED,
                    font=(family, 8, "bold"))
    style.layout("Library.Search.TEntry", [("Entry.padding", {"sticky": "nsew",
                 "children": [("Entry.textarea", {"sticky": "nsew"})]})])
    style.configure("Library.Search.TEntry", fieldbackground="#ffffff", foreground=INK,
                    bordercolor="#dadee9", lightcolor="#ffffff", darkcolor="#ffffff", borderwidth=0, relief="flat", padding=(1, 3))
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
    style.configure("Inspector.Tool.TButton", background="#edf3fb", foreground="#315d8d",
                    borderwidth=0, relief="flat")
    style.map("Inspector.Tool.TButton", background=[("active", "#e4effe")])
    style.configure("Inspector.Season.TCombobox", fieldbackground="#ffffff", background="#ffffff",
                    bordercolor="#dbe5f1", lightcolor="#ffffff", darkcolor="#ffffff",
                    arrowcolor=MUTED, padding=(7, 4), arrowsize=10)
    style.map("Inspector.Season.TCombobox", fieldbackground=[("readonly", "#ffffff")],
              selectbackground=[("readonly", "#ffffff")], selectforeground=[("readonly", INK)])
    style.configure("Library.Treeview", background="white", fieldbackground="white",
                    foreground=INK, rowheight=24)
    style.configure("Library.Treeview.Heading", background="#e7ebf0", foreground=INK,
                    padding=(6, 4), relief="flat")
    style.map("Source.Treeview", background=[("selected", "#d4e5fa")], foreground=[("selected", "#1c5597")])
    style.configure("Episode.Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=INK, rowheight=66, borderwidth=0, bordercolor=PANEL, lightcolor=PANEL, darkcolor=PANEL, padding=0)
    style.configure("Episode.Treeview.Heading", background=PANEL, foreground=MUTED, borderwidth=0)
    style.map("Episode.Treeview", background=[("selected", "#e4effe")], foreground=[("selected", "#1c2a3b")])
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
    for name, color, border in (("SearchBox", "#ffffff", "#dbe5f1"), ("Show", "#e9f1fc", None), ("ActivePoster", "#e8f1ff", "#8ab3ec")):
        round_frame(style, name, color, border)


def round_frame(style, name, color, border):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    # Stretch the center of a tiny antialiased frame and preserve its corners.
    side = 25
    source = Image.new("RGBA", (side * 4, side * 4))
    draw = ImageDraw.Draw(source)
    draw.rounded_rectangle((0, 0, side * 4 - 1, side * 4 - 1), radius=36,
                           fill=color, outline=border, width=5)
    png = BytesIO()
    source.resize((side, side), Image.Resampling.LANCZOS).save(png, "PNG")
    root = style.master._root()
    image = tk.PhotoImage(master=root, data=png.getvalue(), format="png")
    if not hasattr(root, "_library_style_assets"):
        root._library_style_assets = []
    root._library_style_assets.append(image)
    element = f"{name}.sketchBackground"
    if element not in style.element_names():
        style.element_create(element, "image", image, border=(10, 10, 10, 10), sticky="nsew")
    style.layout(f"{name}.TFrame", [(element, {"sticky": "nsew"})])
