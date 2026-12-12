"""Reusable, native Tk controls for Drive Catalog's desktop surfaces."""

from dataclasses import dataclass
from io import BytesIO
import tkinter as tk


@dataclass(frozen=True)
class ControlTokens:
    """Semantic colors for the app controls, separate from the poster surfaces."""

    surface: str = "#ffffff"
    muted_surface: str = "#f3f6fa"
    ink: str = "#182331"
    hint: str = "#536b85"
    border: str = "#dbe5f1"
    focus: str = "#2563bb"
    hover: str = "#edf3fb"
    selected: str = "#e4effe"
    primary: str = "#205db5"
    primary_hover: str = "#194f9e"
    primary_pressed: str = "#174689"
    destructive: str = "#a12735"
    destructive_hover: str = "#fff0f2"
    disabled: str = "#677c95"


TOKENS = ControlTokens()


def library_menu(parent, **options):
    """Keep native Aqua menus; give other Tk menus the panel's visual language."""
    if parent.tk.call("tk", "windowingsystem") != "aqua":
        defaults = {
            "background": TOKENS.surface,
            "foreground": TOKENS.ink,
            "activebackground": TOKENS.selected,
            "activeforeground": TOKENS.ink,
            "disabledforeground": TOKENS.disabled,
            "borderwidth": 1,
            "activeborderwidth": 0,
            "relief": "solid",
            "selectcolor": TOKENS.primary,
        }
        options = defaults | options
    options.setdefault("tearoff", False)
    return tk.Menu(parent, **options)


def configure_primitives(style, family):
    """Style standard ttk classes so current and future dialogs inherit defaults."""
    t = TOKENS
    style.configure(".", foreground=t.ink, background=t.surface)
    root = style.master._root()
    for klass in ("Text", "Listbox"):
        for option, value in (("background", t.surface), ("foreground", t.ink),
                              ("selectBackground", t.selected), ("selectForeground", t.ink),
                              ("highlightBackground", t.border), ("highlightColor", t.focus)):
            root.option_add(f"*{klass}.{option}", value, "widgetDefault")
    style.configure("TFrame", background=t.surface)
    style.configure("TLabel", foreground=t.ink, background=t.surface)
    style.configure("TSeparator", background=t.border)
    style.configure("TLabelframe", background=t.surface, bordercolor=t.border,
                    lightcolor=t.border, darkcolor=t.border, relief="solid")
    style.configure("TLabelframe.Label", background=t.surface, foreground=t.ink,
                    font=(family, 10, "bold"))
    style.configure("TEntry", fieldbackground=t.surface, foreground=t.ink, insertcolor=t.ink,
                    selectbackground=t.selected, selectforeground=t.ink, padding=(9, 5),
                    bordercolor=t.border, lightcolor=t.surface, darkcolor=t.surface)
    style.map("TEntry", bordercolor=[("focus", t.focus)],
              fieldbackground=[("disabled", t.muted_surface)])
    field = frame_element(style, "TEntry", ((t.surface, t.border), (t.muted_surface, t.border), (t.surface, t.focus)),
                          states=("disabled", "focus"), inset=0)
    if field:
        style.layout("TEntry", [(field, {"sticky": "nsew", "children": [
            ("Entry.padding", {"sticky": "nsew", "children": [
                ("Entry.textarea", {"sticky": "nsew"}),
            ]}),
        ]})])
    for name in ("TCombobox", "TSpinbox"):
        style.configure(name, fieldbackground=t.surface, background=t.surface, foreground=t.ink,
                        bordercolor=t.border, lightcolor=t.surface, darkcolor=t.surface,
                        insertcolor=t.ink, arrowcolor=t.hint, padding=(8, 4), arrowsize=11)
        style.map(name, bordercolor=[("focus", t.focus)],
                  fieldbackground=[("disabled", t.muted_surface), ("readonly", t.surface)],
                  selectbackground=[("readonly", t.surface), ("!readonly", t.selected)],
                  selectforeground=[("!disabled", t.ink)])
    style.configure("TMenubutton", background=t.surface, foreground=t.ink,
                    bordercolor=t.border, lightcolor=t.surface, darkcolor=t.surface,
                    arrowcolor=t.hint, padding=(9, 5), relief="flat", arrowsize=11)
    style.map("TMenubutton", background=[("disabled", t.muted_surface), ("active", t.hover)],
              bordercolor=[("focus", t.focus)])
    configure_menu_button(style)
    for name in ("TCheckbutton", "TRadiobutton"):
        style.configure(name, padding=(0, 4), background=t.surface, foreground=t.ink,
                        indicatorbackground=t.surface, indicatorforeground=t.ink,
                        bordercolor=t.hint, focuscolor=t.focus)
        style.map(name, indicatorbackground=[("selected", t.primary), ("disabled", t.muted_surface)],
                  indicatorforeground=[("selected", t.surface)], foreground=[("disabled", t.disabled)])
    configure_selection_controls(style)
    style.configure("TNotebook", background=t.surface, bordercolor=t.border,
                    lightcolor=t.border, darkcolor=t.border, borderwidth=1)
    style.configure("TNotebook.Tab", background=t.muted_surface, foreground=t.hint, padding=(12, 7))
    style.map("TNotebook.Tab", background=[("selected", t.surface), ("active", t.hover)],
              foreground=[("selected", t.ink)])
    style.configure("Treeview", background=t.surface, fieldbackground=t.surface, foreground=t.ink,
                    bordercolor=t.border, lightcolor=t.border, darkcolor=t.border, rowheight=27)
    style.configure("Treeview.Heading", background=t.muted_surface, foreground=t.hint,
                    bordercolor=t.border, lightcolor=t.muted_surface, darkcolor=t.muted_surface,
                    relief="flat", padding=(8, 5))
    style.map("Treeview", background=[("selected", t.selected)], foreground=[("selected", t.ink)])
    for direction in ("Horizontal", "Vertical"):
        style.configure(f"{direction}.TProgressbar", background=t.primary, troughcolor=t.muted_surface,
                        lightcolor=t.primary, darkcolor=t.primary, bordercolor=t.border)
    # Select an intent where necessary. Outline is the inherited default.
    configure_button(style, "TButton", t.surface, t.ink, t.border, t.hover, t.selected)
    configure_button(style, "Primary.TButton", t.primary, t.surface, t.primary, t.primary_hover, t.primary_pressed)
    configure_button(style, "Danger.TButton", t.surface, t.destructive, t.border,
                     t.destructive_hover, "#ffe1e6")
    configure_button(style, "Ghost.TButton", t.surface, t.ink, t.surface, t.hover, t.selected)
    configure_button(style, "Library.Tool.TButton", "#f3f7fc", "#315d8d", "#f3f7fc", "#e3eefb", "#d3e5fb",
                     padding=(8, 5))
    configure_button(style, "Inspector.Tool.TButton", "#edf3fb", "#315d8d", "#edf3fb",
                     t.selected, "#d3e5fb", padding=(8, 5))


def configure_button(style, name, background, foreground, border, hovered, pressed, padding=(10, 5)):
    t = TOKENS
    style.configure(name, background=background, foreground=foreground, bordercolor=border,
                    lightcolor=background, darkcolor=background, relief="flat", padding=padding,
                    focuscolor=t.focus, focusthickness=1)
    style.map(name, background=[("disabled", t.muted_surface), ("pressed", pressed), ("active", hovered)],
              foreground=[("disabled", t.disabled)])
    assets = (
        (background, border),
        (t.muted_surface, t.border),
        (pressed, border),
        (background, t.focus),
        (hovered, border),
    )
    element = frame_element(style, name, assets, states=("disabled", "pressed", "focus", "active"), inset=0)
    if element:
        style.layout(name, [(element, {"sticky": "nsew", "children": [
            ("Button.padding", {"sticky": "nsew", "children": [
                ("Button.label", {"sticky": "nsew"}),
            ]}),
        ]})])


def configure_menu_button(style):
    t = TOKENS
    surface = frame_element(style, "TMenubutton",
                            ((t.surface, t.border), (t.muted_surface, t.border),
                             (t.surface, t.focus), (t.hover, t.border)),
                            states=("disabled", "focus", "active"), inset=0)
    if not surface:
        return
    from PIL import Image, ImageDraw  # frame_element already verified the optional dependency.

    indicator = "CatalogMenu.chevron"
    if indicator not in style.element_names():
        root = style.master._root()
        size, scale = 13, 4
        source = Image.new("RGBA", (size * scale, size * scale))
        ImageDraw.Draw(source).line([(3 * scale, 5 * scale), (6 * scale, 8 * scale), (9 * scale, 5 * scale)],
                                    fill=t.hint, width=6, joint="curve")
        png = BytesIO()
        source.resize((size, size), Image.Resampling.LANCZOS).save(png, "PNG")
        image = tk.PhotoImage(master=root, data=png.getvalue(), format="png")
        root._library_style_assets.append(image)
        style.element_create(indicator, "image", image, sticky="")
    for name, icon_only in (("TMenubutton", False), ("Library.Icon.TMenubutton", True)):
        contents = [("Menubutton.label", {"side": "left", "sticky": ""})]
        if not icon_only:
            contents.insert(0, (indicator, {"side": "right", "sticky": ""}))
        style.layout(name, [(surface, {"sticky": "nsew", "children": [
            ("Menubutton.padding", {"sticky": "nsew", "children": contents}),
        ]})])


def configure_selection_controls(style):
    """Use a drawn check/radio mark without replacing the native control."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    root = style.master._root()
    root._library_style_assets = getattr(root, "_library_style_assets", [])
    t = TOKENS
    for name in ("Checkbutton", "Radiobutton"):
        mark = f"Catalog{name}.indicator"
        if mark not in style.element_names():
            images = []
            for selected, disabled in ((False, False), (True, False), (False, True), (True, True)):
                # Render four times larger for crisp edges after downsampling.
                source = Image.new("RGBA", (76, 56))
                paint = ImageDraw.Draw(source)
                fill = (t.disabled if selected else t.muted_surface) if disabled else (
                    t.primary if selected else t.surface)
                edge = fill if selected else t.disabled
                box = (1, 1, 53, 53)
                if name == "Checkbutton":
                    paint.rounded_rectangle(box, radius=12, fill=fill, outline=edge, width=4)
                    if selected:
                        paint.line(((13, 27), (23, 37), (42, 17)), fill=t.surface, width=6, joint="curve")
                else:
                    paint.ellipse(box, fill=fill, outline=edge, width=4)
                    if selected:
                        paint.ellipse((18, 18, 36, 36), fill=t.surface)
                png = BytesIO()
                source.resize((19, 14), Image.Resampling.LANCZOS).save(png, "PNG")
                images.append(tk.PhotoImage(master=root, data=png.getvalue(), format="png"))
            root._library_style_assets.extend(images)
            style.element_create(mark, "image", images[0],
                                 ("disabled", "selected", images[3]),
                                 ("disabled", images[2]), ("selected", images[1]), sticky="")
        style.layout(f"T{name}", [(f"{name}.padding", {"sticky": "nsew", "children": [
            (mark, {"side": "left", "sticky": ""}),
            (f"{name}.focus", {"side": "left", "sticky": "w", "children": [
                (f"{name}.label", {"sticky": "nsew"}),
            ]}),
        ]})])


def rounded_frame(style, name, color, border, radius=9):
    """Adapt illustrated/library-specific frames to the same rounded primitive."""
    element = frame_element(style, name, ((color, border),), radius=radius)
    if element:
        style.layout(f"{name}.TFrame", [(element, {"sticky": "nsew"})])


def frame_element(style, name, colors, radius=7, states=(), inset=None):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None  # Clam's configured colors and focus survive without Pillow.
    element = f"{name}.catalogSurface"
    if element in style.element_names():
        return element
    side = radius * 2 + 5
    root = style.master._root()
    images = []
    for color, border in colors:
        source = Image.new("RGBA", (side * 4, side * 4))
        ImageDraw.Draw(source).rounded_rectangle(
            (0, 0, source.width - 1, source.height - 1),
            radius=radius * 4, fill=color, outline=border, width=4
        )
        buffer = BytesIO()
        source.resize((side, side), Image.Resampling.LANCZOS).save(buffer, "PNG")
        images.append(tk.PhotoImage(master=root, data=buffer.getvalue(), format="png"))
    # The image element does not retain Tkinter's Python references.
    root._library_style_assets = getattr(root, "_library_style_assets", []) + images
    state_images = tuple(zip(states, images[1:]))
    options = {"border": (radius + 1,) * 4, "sticky": "nsew"}
    if inset is not None:
        options["padding"] = inset
    style.element_create(element, "image", images[0], *state_images, **options)
    return element
