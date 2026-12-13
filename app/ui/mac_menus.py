"""App-wide actions in the real Aqua menu bar, with native special menus."""
import tkinter as tk
from tkinter import messagebox, ttk


def bind_library_shortcuts(app):
    window = app.window
    mac = window.tk.call("tk", "windowingsystem") == "aqua"
    modifier = "Command" if mac else "Control"
    actions = (
        ("plus", lambda: app.grid_view.zoom_by(1)),
        ("equal", lambda: app.grid_view.zoom_by(1)),
        ("minus", lambda: app.grid_view.zoom_by(-1)),
        ("0", app.grid_view.actual_size),
    )
    for key, action in actions:
        window.bind(f"<{modifier}-{key}>", lambda _, action=action: action())
    if mac:
        window.bind("<Command-Shift-s>", lambda _: app.toggle_sidebar())
        window.bind("<Command-Shift-e>", lambda _: app.toggle_inspector())


def install_mac_menu(app):
    """Tk gives .apple, .window and .help native macOS roles."""
    window = app.window
    if window.tk.call("tk", "windowingsystem") != "aqua":
        return
    bar = tk.Menu(window, name="menubar", tearoff=False)

    def section(title, name=None):
        options = {} if name is None else {"name": name}
        menu = tk.Menu(bar, tearoff=False, **options)
        bar.add_cascade(label=title, menu=menu)
        return menu

    def active(action):
        return lambda: action() if not app.busy else None

    def select_all():
        widget = window.focus_get()
        if isinstance(widget, (tk.Entry, ttk.Entry)):
            widget.selection_range(0, "end")
        elif isinstance(widget, tk.Text):
            widget.tag_add("sel", "1.0", "end-1c")

    def edit_event(action):
        widget = window.focus_get()
        if isinstance(widget, (tk.Entry, ttk.Entry, tk.Text)):
            widget.event_generate(action)

    def about():
        messagebox.showinfo("About Drive Catalog", "Browse and search cataloged external drives, even when they're unplugged.",
                            parent=window)

    program = section("Drive Catalog", "apple")
    program.add_command(label="About Drive Catalog", command=about)
    program.add_separator()
    program.add_command(label="Preferences…", accelerator="Command-,", command=app.edit_preferences)
    program.add_separator()

    files = section("File")
    files.add_command(label="Add Drive…", command=active(app.add_drive))
    files.add_command(label="Rescan Selected Drive", command=active(app.rescan_drive))
    files.add_command(label="Library Sync…", command=active(app.open_sync_window))
    files.add_separator()
    files.add_command(label="File Info…", command=active(app.edit_selection))
    files.add_command(label="Copy to Folder…", command=active(app.copy_selection))
    files.add_command(label="Rename File…", command=active(app.rename_selection))

    edit = section("Edit")
    for action in ("Cut", "Copy", "Paste"):
        edit.add_command(label=action, accelerator=f"Command-{dict(Cut='X', Copy='C', Paste='V')[action]}",
                         command=lambda action=action: edit_event(f"<<{action}>>"))
    edit.add_separator()
    edit.add_command(label="Select All", accelerator="Command-A", command=select_all)

    view = section("View")
    view.add_command(label="Toggle Sidebar", accelerator="Shift-Command-S", command=app.toggle_sidebar)
    view.add_command(label="Toggle Inspector", accelerator="Shift-Command-E", command=app.toggle_inspector)
    view.add_separator()
    view.add_command(label="Find", accelerator="Command-F", command=app.focus_search)
    view.add_separator()
    view.add_command(label="Cover Grid", command=lambda: app.choose_inventory_view("Covers"))
    view.add_command(label="File List", command=lambda: app.choose_inventory_view("List"))
    view.add_command(label="Duplicate Review", command=lambda: app.tabs.select(1))
    view.add_command(label="Organized View", command=lambda: app.tabs.select(2))
    view.add_separator()
    view.add_command(label="Zoom In", accelerator="Command-+", command=lambda: app.grid_view.zoom_by(1))
    view.add_command(label="Zoom Out", accelerator="Command--", command=lambda: app.grid_view.zoom_by(-1))
    view.add_command(label="Actual Size", accelerator="Command-0", command=app.grid_view.actual_size)
    view.add_separator()
    view.add_command(label="Toggle Full Screen", accelerator="Control-Command-F",
                     command=lambda: window.attributes("-fullscreen", not bool(window.attributes("-fullscreen"))))
    window.bind("<Control-Command-f>", lambda _: view.invoke("Toggle Full Screen"))

    integrations = section("Integrations")
    integrations.add_command(label="Ask Catalog…", command=app.ask_catalog)
    integrations.add_command(label="Trakt watched history…", command=app.open_trakt_history)

    section("Window", "window")  # AppKit supplies the system window commands.
    help_menu = section("Help", "help")
    help_menu.add_command(label="Library Shortcuts", command=lambda: messagebox.showinfo(
        "Library Shortcuts", "Command-F: Find\nCommand-+/−: Change cover size\nCommand-0: Actual size\n"
        "Arrow keys: Move between covers\nReturn: Open\nEscape: Deselect\nShift-F10: File menu", parent=window))
    window.configure(menu=bar)
    app.native_menu = bar
