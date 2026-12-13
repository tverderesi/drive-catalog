"""GUI entry point for Drive Catalog."""
import json
import sqlite3
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from app.ui.library_components import library_menu
from app.domain.classification import LIBRARY_CATEGORIES, content_type
from app.application.copy_files import copy_catalog_files
from app.application.service import CatalogService
from app.application.jobs import BackgroundJob
from app.infrastructure.drive_registry import DriveRegistry
from app.infrastructure.connection_credentials import ConnectionCredentials
from app.infrastructure.manual_media import ShowDetailsRepository, save_file_info
from app.domain.media_tags import technical_tags
from app.domain.metadata import CATEGORY_COLUMNS, visible_metadata
from app.domain.cover_library import Cover, ShowGroup, episode_title, release_year
from app.ui.cover_grid import CoverGrid
from app.ui.ask_catalog import open_ask_catalog, open_ai_settings
from app.ui.drive_registry import DriveLabelDialog, open_drive_registry
from app.ui.library_icons import CATEGORY_ICONS, library_icon
from app.ui.mac_menus import bind_library_shortcuts, install_mac_menu
from app.ui.library_preferences import open_preferences, read_preferences, save_preferences
from app.ui.library_style import configure_library_style
from app.ui.file_actions import choose_copy_folder, confirm_rename
from app.ui.manual_show_editor import open_show_editor
from app.ui.metadata_editor import edit_metadata, edit_metadata_batch
from app.ui.show_inspector import ShowInspector
from app.ui.synced_catalog import open_synced_catalog
from app.ui.trakt_dialog import open_trakt
from app.ui.online_lookup import open_lookup

def display_size(size):
    amount = float(size)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if amount < 1024 or unit == "PiB":
            return f"{size} B" if unit == "B" else f"{amount:,.1f} {unit}"
        amount /= 1024


class MenuCommand:
    def __init__(self, menu, index):
        self.menu = menu
        self.index = index

    def configure(self, **values):
        if "text" in values:
            values["label"] = values.pop("text")
        self.menu.entryconfigure(self.index, **values)


class Catalog:
    def __init__(self, window, database, service=None):
        self.window = window
        self.service = service if service is not None else CatalogService(database)
        self.repository = self.service.repository
        self.show_details = ShowDetailsRepository(database)
        self.drive_registry = DriveRegistry(database)
        self.preferences_path = Path(database).with_name("preferences.json")
        self.preferences = read_preferences(self.preferences_path)
        self.job = None
        self._tmdb_token = ""
        self.connections = ConnectionCredentials()
        self.ask_profile_path = Path(database).with_name("ask-ai.json")
        self.organizing = False
        self.copying = False
        self.busy = False
        self.search_timer = None
        window.title("Drive Catalog")
        icon_path = Path(__file__).resolve().parents[1] / "assets" / "drive_catalog.png"
        if icon_path.is_file():
            self.app_icon = tk.PhotoImage(master=window, file=str(icon_path))
            window.iconphoto(True, self.app_icon)
        window.geometry("1108x710")
        window.minsize(900, 550)
        window.protocol("WM_DELETE_WINDOW", self.close)
        menu = library_menu(window)
        integrations = library_menu(menu)
        integrations.add_command(label="Trakt watched history...", command=self.open_trakt_history)
        integrations.add_command(label="Ask Catalog…", command=self.ask_catalog)
        menu.add_cascade(label="Integrations", menu=integrations)
        window.configure(menu=menu)
        configure_library_style(ttk.Style(window))
        self.icons = {name: library_icon(window, name) for name in
                      {*CATEGORY_ICONS.values(), "drive", "search", "list", "plus", "more"}}
        main = ttk.Frame(window, padding=(0, 0), style="Library.TFrame")
        main.pack(fill="both", expand=True)
        toolbar = ttk.Frame(main, style="Library.TFrame", padding=(18, 17))
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="Drive Catalog", style="Library.Title.TLabel").pack(side="left")
        self.search = tk.StringVar()
        self.ask_button = ttk.Button(toolbar, text="Ask Catalog", style="Library.Tool.TButton",
                                     command=self.ask_catalog)
        self.ask_button.pack(side="right", padx=(8, 0))
        search_box = ttk.Frame(toolbar, style="SearchBox.TFrame", padding=(8, 3))
        search_box.pack(side="right")
        search_icon = ttk.Label(search_box, image=self.icons["search"], style="SearchBox.TLabel")
        search_icon.pack(side="left", padx=(2, 5))
        self.search_entry = tk.Entry(search_box, textvariable=self.search, width=25, font="TkDefaultFont",
                                     background="#ffffff", foreground="#182331", insertbackground="#182331",
                                     highlightthickness=0, borderwidth=0, relief="flat")
        self.search_entry.pack(side="left")
        search_hint = ttk.Label(search_box, text="⌘F" if window.tk.call("tk", "windowingsystem") == "aqua" else "Ctrl F",
                                style="SearchBox.Hint.TLabel")
        search_hint.pack(side="right", padx=(3, 3))
        search_placeholder = ttk.Label(self.search_entry, text="Search the library", style="SearchBox.TLabel")
        def sync_search_placeholder(*_):
            if self.search.get() or window.focus_get() == self.search_entry:
                search_placeholder.place_forget()
            else:
                search_placeholder.place(x=2, rely=.5, anchor="w")
        for child in (search_icon, search_hint, search_placeholder):
            child.bind("<Button-1>", lambda _: self.focus_search())
        self.search_entry.bind("<FocusIn>", sync_search_placeholder)
        self.search_entry.bind("<FocusOut>", sync_search_placeholder)
        self.search.trace_add("write", sync_search_placeholder)
        sync_search_placeholder()
        self.search.trace_add("write", self.schedule_refresh)
        for shortcut in ("<Control-f>", "<Command-f>") if window.tk.call("tk", "windowingsystem") == "aqua" else ("<Control-f>",):
            window.bind(shortcut, self.focus_search)
        self.search_entry.bind("<Escape>", lambda _: self.search.set(""))
        prefs_hotkey = "<Command-comma>" if window.tk.call("tk", "windowingsystem") == "aqua" else "<Control-comma>"
        window.bind(prefs_hotkey, self.edit_preferences)
        self.summary = tk.StringVar()
        tk.Frame(main, height=1, background="#e9edf5", takefocus=False).pack(fill="x")
        self.category = tk.StringVar(value="All types")
        self.visible_summary = tk.StringVar()
        footer = ttk.Frame(main, style="SketchFooter.TFrame", padding=(16, 12))
        footer.pack(side="bottom", fill="x")
        self.scan_progress = ttk.Progressbar(footer, maximum=100, mode="determinate")
        self.scan_progress.pack(fill="x", pady=(0, 5))
        self.scan_progress.pack_forget()
        self.status = tk.StringVar()
        self.status_label = ttk.Label(footer, textvariable=self.status, wraplength=720, style="SketchFooter.TLabel")
        self.status_label.pack(side="left", anchor="w")
        hints = ttk.Frame(footer, style="SketchFooter.TFrame")
        hints.pack(side="right")
        for key, label in (("Arrows", "Move"), ("Enter", "Open"), ("Esc", "Back"), ("Shift F10", "File menu")):
            ttk.Label(hints, text=key, style="Shortcut.TLabel").pack(side="left", padx=(8, 4))
            ttk.Label(hints, text=label, style="SketchFooter.TLabel").pack(side="left")
        body = ttk.Panedwindow(main, orient='horizontal', style='Library.TPanedwindow')
        body.pack(fill='both', expand=True)
        self.body = body
        sidebar = ttk.Frame(body, padding=(12, 15), style="Source.TFrame")
        body.add(sidebar, weight=0)
        self.sidebar = sidebar
        ttk.Label(sidebar, text="LIBRARY", style="Source.Caption.TLabel").pack(anchor="w", padx=(8, 0), pady=(5, 0))
        self.navigation = ttk.Treeview(sidebar, show="tree", selectmode="browse",
                                       height=5, style="Source.Treeview")
        self.navigation.column("#0", width=150, stretch=False)
        self.primary_categories = ("All types", "Movies & videos", "TV shows", "Pictures", "Other")
        titles = {"All types": "All files", "Movies & videos": "Movies", "TV shows": "TV Shows", "Other": "Other files"}
        self.category_titles = titles
        for category in self.primary_categories:
            self.navigation.insert("", "end", iid=category, text=f"  {titles.get(category, category)}",
                                   image=self.icons[CATEGORY_ICONS[category]])
        self.navigation.pack(fill="x")
        self.navigation.selection_set("All types")
        self.navigation.bind("<<TreeviewSelect>>", self.select_category)
        tk.Frame(sidebar, height=1, background="#e9edf5", takefocus=False).pack(fill="x", padx=8, pady=(18, 20))
        ttk.Label(sidebar, text="DRIVES", style="Source.Caption.TLabel").pack(anchor="w", padx=(8, 0), pady=(0, 1))
        self.drive = tk.StringVar()
        self.drives = ttk.Treeview(sidebar, show="tree", selectmode="browse", height=3, style="Drive.Source.Treeview")
        self.drives.column("#0", width=150, stretch=False)
        self.drives.pack(fill="x")
        self.drives.bind("<<TreeviewSelect>>", self.select_drive)
        self.add = ttk.Button(sidebar, text="Add drive", image=self.icons["plus"], compound="left",
                              style="Library.Tool.TButton", command=self.add_drive)
        self.add.pack(anchor="w", padx=(8, 0), pady=(7, 3))
        self.rescan = ttk.Button(sidebar, text="Rescan drive", style="Library.Tool.TButton", command=self.rescan_drive)
        self.rescan.pack(anchor="w", padx=(8, 0))
        library = ttk.Frame(body, style="Gallery.TFrame")
        body.add(library, weight=4)
        library_header = ttk.Frame(library, padding=(23, 19, 15, 11), style="Gallery.TFrame")
        library_header.pack(fill="x")
        section = ttk.Frame(library_header, style="Gallery.TFrame")
        section.pack(side="left")
        self.library_title = ttk.Label(section, text="All files", style="Gallery.Title.TLabel")
        self.library_title.pack(anchor="w")
        ttk.Label(section, textvariable=self.visible_summary, style="Gallery.TLabel").pack(anchor="w", pady=(3, 0))
        self.view_controls = ttk.Frame(library_header, style="Gallery.TFrame")
        self.view_controls.pack(side="right", anchor="n", pady=3)
        actions = ttk.Menubutton(self.view_controls, image=self.icons["more"], text="Library actions",
                                 compound="image", style="Library.Icon.TMenubutton")
        self.library_menu = library_menu(actions)
        for index, label in enumerate(("Inventory", "Duplicate review", "Organized view")):
            self.library_menu.add_command(label=label, command=lambda index=index: self.tabs.select(index))
        self.library_menu.add_separator()
        self.library_menu.add_command(label="Organize files on drive…", command=self.organize_drive)
        self.library_menu.add_command(label="Install optional tools", command=self.install_media_tools)
        self.library_menu.add_separator()
        categories = library_menu(self.library_menu)
        for category in LIBRARY_CATEGORIES:
            if category not in self.primary_categories:
                categories.add_command(label=category, command=lambda category=category: self.choose_category(category))
        self.library_menu.add_cascade(label="More categories", menu=categories)
        self.library_menu.add_command(label="Drive labels…", command=self.manage_drive_labels)
        self.library_menu.add_command(label="Preferences…", command=self.edit_preferences)
        self.library_menu.add_command(label="Library Sync…", command=self.open_sync_window)
        size = library_menu(self.library_menu)
        size.add_command(label="Larger Covers", command=lambda: self.grid_view.zoom_by(1))
        size.add_command(label="Smaller Covers", command=lambda: self.grid_view.zoom_by(-1))
        size.add_command(label="Actual Size", command=lambda: self.grid_view.actual_size())
        self.library_menu.add_cascade(label="Cover Size", menu=size)
        actions.configure(menu=self.library_menu)
        actions.pack(side="right")
        self.organize = MenuCommand(self.library_menu, 4)
        self.dependencies = MenuCommand(self.library_menu, 5)
        self.update_dependency_button()
        tk.Frame(library, height=3, background="#e9edf5", takefocus=False).pack(fill="x", padx=16)
        self.tabs = ttk.Notebook(library, style="Library.TNotebook")
        self.tabs.pack(fill="both", expand=True, padx=(12, 9), pady=(5, 0))
        inspector_host = ttk.Frame(body, width=314, style="Inspector.TFrame")
        inspector_host.pack_propagate(False)
        body.add(inspector_host, weight=0)
        self.inspector_host = inspector_host
        self.file_inspector = ttk.Frame(inspector_host, padding=(12, 10), style="Inspector.TFrame")
        inspector = self.file_inspector
        inspector.pack(fill="both", expand=True)
        self.inspector_caption = tk.StringVar(value="SELECTED FILE")
        ttk.Label(inspector, textvariable=self.inspector_caption, style="Inspector.Caption.TLabel").pack(anchor='w', pady=(0, 8))
        self.trash_button = ttk.Button(inspector, text='Move to Trash', command=self.trash_selected, state='disabled', style='Danger.TButton')
        self.trash_button.pack(side="bottom", fill='x', pady=3)
        self.lookup_button = ttk.Button(inspector, text='Look up online', command=self.lookup_selected, state='disabled', style='Inspector.Tool.TButton')
        self.lookup_button.pack(side="bottom", fill='x', pady=3)
        self.edit_button = ttk.Button(inspector, text='File Info…', command=self.edit_selection, state='disabled', style='Primary.TButton')
        self.edit_button.pack(side="bottom", fill='x', pady=3)
        self.copy_button = ttk.Button(inspector, text='Copy to folder', command=self.copy_selection, state='disabled', style='Inspector.Tool.TButton')
        self.copy_button.pack(side="bottom", fill='x', pady=3)
        self.inspector_art = ttk.Label(inspector, style="Inspector.TLabel")
        self.inspector_art.pack(anchor='center', pady=(4, 12))
        self.inspector_title = tk.StringVar(value='Select a file')
        ttk.Label(inspector, textvariable=self.inspector_title, wraplength=240, style="Inspector.Title.TLabel").pack(anchor='w')
        self.inspector_text = tk.StringVar(value='Artwork and metadata appear here.')
        detail_body = ttk.Frame(inspector, style="Inspector.TFrame")
        detail_body.pack(fill="both", expand=True, pady=(8, 4))
        self.inspector_description = tk.Text(detail_body, height=8, width=1, wrap="word",
                                             background="#f8fafd", foreground="#182331",
                                             borderwidth=0, highlightthickness=0, padx=0, pady=3,
                                             font="TkDefaultFont", state="disabled")
        scrollbar = ttk.Scrollbar(detail_body, command=self.inspector_description.yview)
        self.inspector_description.pack(side="left", fill="both", expand=True)
        def description_scroll(first, last):
            if float(first) <= 0 and float(last) >= 1:
                scrollbar.pack_forget()
            elif not scrollbar.winfo_manager():
                scrollbar.pack(side="right", fill="y", before=self.inspector_description)
            scrollbar.set(first, last)
        self.inspector_description.configure(yscrollcommand=description_scroll)
        self.inspector_text.trace_add("write", self.render_inspector_text)
        self.render_inspector_text()
        self.inventory_view = tk.StringVar(value=self.preferences.view)
        self.catalog = self.table("Inventory", [
            ("Drive", 120), ("Path on drive", 530), ("File type", 125),
            ("Resolution", 90), ("Size", 85)])
        self.matches = self.table("Duplicate review", [
            ("Likely match", 290), ("Drive", 110), ("Path on drive", 320),
            ("Resolution", 85), ("Size", 85), ("Review", 150)])
        self.organized = self.table("Organized view", [("Category", 150), ("Drive", 120), ("Path on drive", 530), ("Resolution", 90), ("Size", 85)])
        self.tabs.bind("<<NotebookTabChanged>>", lambda _: self.refresh())
        self.load_drives()
        self.change_inventory_view()
        bind_library_shortcuts(self)
        install_mac_menu(self)

    def toggle_sidebar(self):
        if str(self.sidebar) in self.body.panes():
            self.body.forget(self.sidebar)
        else:
            self.body.insert(0, self.sidebar, weight=0)
        return "break"

    def toggle_inspector(self):
        if str(self.inspector_host) in self.body.panes():
            self.body.forget(self.inspector_host)
        else:
            self.body.add(self.inspector_host, weight=0)
        return "break"

    def table(self, title, columns):
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text=title)
        content = frame
        if title == "Inventory":
            self.grid_view = CoverGrid(frame, self.view_controls, self.repository.cover_artwork,
                                       self.update_inspector, self.show_selected, self.popup_file_menu,
                                       lambda: self.show_inspector.focus_episodes(), self.show_details, self.edit_show)
            self.show_inspector = ShowInspector(self.grid_view.cards, self.icons["tv"], self.show_selected,
                                                self.popup_file_menu, self.edit_batch, self.grid_view.back,
                                                self.episode_selection_changed, self.fetch_show_metadata,
                                                self.lookup_show_info)
            self.grid_view.episode_panel = self.show_inspector
            self.grid_view.sort_by.set(self.preferences.sort)
            self.grid_view.generated_covers = self.preferences.generated_covers
            self.grid_view.sort_control.pack(side="right", padx=(6, 7))
            switcher = ttk.Frame(self.view_controls, style="GtkStrip.TFrame", padding=2)
            switcher.pack(side="right")
            self.mode_buttons = {}
            for view in ("Covers", "List"):
                button = ttk.Button(switcher, text=view, image=self.icons["grid" if view == "Covers" else "list"],
                                    compound="image", style="Library.Tool.TButton",
                                    command=lambda view=view: self.choose_inventory_view(view))
                button.pack(side="left")
                self.mode_buttons[view] = button
            self.grid_view.pack(fill="both", expand=True)
            content = ttk.Frame(frame)
            self.list_frame = content
        table = ttk.Treeview(content, columns=tuple(label for label, _ in columns),
                             show="headings", selectmode="extended", style="Library.Treeview")
        table.tag_configure("stripe", background="#eef2f8")
        table.entries = {}
        table.base_columns = columns
        for label, width in columns:
            table.heading(label, text=label)
            table.column(label, width=width, stretch=label == "Path on drive")
        vertical = ttk.Scrollbar(content, command=table.yview)
        horizontal = ttk.Scrollbar(content, orient="horizontal", command=table.xview)
        table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)
        table.bind("<Double-1>", self.show_file)
        table.bind("<<TreeviewSelect>>", lambda _: self.update_inspector())
        table.bind("<Return>", lambda _: self.edit_selection())
        table.bind("<Shift-F10>", self.table_keyboard_menu)
        table.bind("<Button-3>", self.table_file_menu)
        if self.window.tk.call("tk", "windowingsystem") == "aqua":
            for sequence in ("<Button-2>", "<Control-Button-1>"):
                table.bind(sequence, self.table_file_menu)
        return table

    def table_keyboard_menu(self, event):
        self.popup_file_menu(event.widget.winfo_rootx() + 32, event.widget.winfo_rooty() + 36)
        return "break"

    def table_file_menu(self, event):
        table = event.widget
        item = table.identify_row(event.y)
        if item:
            if item not in table.selection():
                table.selection_set(item)
            table.focus(item)
            self.popup_file_menu(event.x_root, event.y_root)
        return "break"

    def popup_file_menu(self, x, y):
        entries = self.selected_entries()
        if not entries:
            return "break"
        menu = library_menu(self.window)
        if len(entries) == 1:
            menu.add_command(label="File Info…", command=self.edit_selection, state="disabled" if self.busy else "normal")
            menu.add_command(label="Saved location…", command=self.show_location)
            if not self.busy:
                entry = entries[0]
                if entry[2] in {"Movies & videos", "TV shows"}:
                    menu.add_command(label="Look up online…", command=lambda: self.lookup_selected(entry))
                menu.add_separator()
                menu.add_command(label="Copy to folder…", command=self.copy_selection)
                menu.add_command(label="Rename file…", command=self.rename_selection)
                menu.add_command(label="Move to Trash…", command=lambda: self.trash_selected(entry))
        elif not self.busy:
            menu.add_command(label=f"File Info for {len(entries)} files…", command=self.edit_batch)
            menu.add_command(label=f"Copy {len(entries)} files to folder…", command=self.copy_selection)
        if menu.index("end") is not None:
            try:
                menu.tk_popup(x, y)
            finally:
                menu.grab_release()
        return "break"

    def edit_selection(self):
        entries = self.selected_entries()
        if len(entries) > 1:
            self.edit_batch()
        elif len(entries) == 1:
            self.edit_selected(entries[0])

    def edit_batch(self):
        entries = self.selected_entries()
        if self.busy or len(entries) < 2:
            return
        keys = [(entry[0], entry[1]) for entry in entries]
        def save(updates):
            count = self.service.update_metadata_batch(keys, updates)
            self.refresh()
            self.status.set(f"Catalog metadata updated for {count} files. Originals were not changed.")
        def load_details(label, relative):
            _, details = self.repository.file_details(label, relative)
            return (json.loads(details["fields"]), details["artwork"]) if details else ({}, None)

        edit_metadata_batch(self.window, len(keys), all(entry[2] == "TV shows" for entry in entries), save,
                            files=entries, load_details=load_details)

    def copy_selection(self):
        entries = self.selected_entries()
        if self.busy or not entries:
            return
        keys = [(entry[0], entry[1]) for entry in entries]
        folder = choose_copy_folder(self.window, keys)
        if folder is None:
            return
        self.busy = True
        self.copying = True
        self.add.configure(state="disabled")
        self.rescan.configure(state="disabled")
        self.organize.configure(state="disabled")
        self.update_dependency_button()
        self.update_inspector()
        self.status.set(f"Copying {len(keys)} selected files...")
        def report(done, total, relative):
            self.status.set(f"Copying {done:,} of {total:,}: {relative}")
        def complete(result):
            self.copying = False
            self.finish_job()
            kind, value = result
            if kind != "complete":
                messagebox.showerror("Copy stopped", str(value), parent=self.window)
                return
            self.status.set(f"Copied {len(value.copied)} files. Skipped {len(value.failed)}.")
            if value.failed:
                errors = "\n".join(f"{file.drive} / {file.relative}: {file.error}" for file in value.failed[:10])
                suffix = f"\nAnd {len(value.failed) - 10} more." if len(value.failed) > 10 else ""
                messagebox.showwarning("Some files could not be copied", errors + suffix, parent=self.window)
        self.start_job(lambda progress: copy_catalog_files(self.service.database, keys, folder, progress=progress),
                       report, complete)

    def rename_selection(self):
        entry = self.selected_entry()
        if not entry or self.busy:
            return
        renamed = confirm_rename(self.window, self.service.database, entry)
        if renamed:
            self.refresh()
            self.status.set(f"Renamed file to {Path(renamed).name}.")

    def focus_search(self, _=None):
        self.search_entry.focus_set()
        self.search_entry.selection_range(0, "end")
        return "break"

    def open_sync_window(self):
        if self.busy:
            return
        active = getattr(self, "sync_window", None)
        if active is not None and active.winfo_exists():
            active.lift()
            return
        self.sync_window = open_synced_catalog(self.window, self.service.database)

    def open_trakt_history(self):
        return open_trakt(self.window, saved_credentials=lambda: self.connections.read("trakt"))

    def ask_catalog(self):
        return open_ask_catalog(self.window, self.service.database, self.ask_profile_path, self.connections)

    def edit_preferences(self, _=None):
        def save(settings):
            save_preferences(self.preferences_path, settings)
            self.preferences = settings
            self.grid_view.generated_covers = settings.generated_covers
            self.grid_view.sort_by.set(settings.sort)
            self.grid_view.descending.set(False)
            self.choose_inventory_view(settings.view)
        def connection_changed(provider):
            if provider == "tmdb":
                self._tmdb_token = ""
        open_preferences(self.window, self.preferences, save, self.connections, connection_changed,
                         lambda parent: open_ai_settings(parent, self.ask_profile_path, self.connections))
        return "break"

    def choose_inventory_view(self, view):
        self.inventory_view.set(view)
        if self.tabs.index("current") != 0:
            self.tabs.select(0)
        self.change_inventory_view()

    def change_inventory_view(self):
        grid = self.inventory_view.get() == "Covers"
        for view, button in self.mode_buttons.items():
            button.state(["pressed"] if view == self.inventory_view.get() else ["!pressed"])
        (self.list_frame if grid else self.grid_view).pack_forget()
        (self.grid_view if grid else self.list_frame).pack(fill="both", expand=True)
        self.refresh()

    def sort_table(self, table, column):
        reverse = getattr(table, 'sort_column', None) == column and not getattr(table, 'sort_reverse', False)
        def key(item):
            value = str(table.set(item, column)).strip()
            if column in {'Season', 'Episode', 'Track', 'Disc', 'Resolution'}:
                try:
                    return 0, int(value.split('/')[0].rstrip('pP'))
                except ValueError:
                    pass
            return 1, value.casefold()
        for position, item in enumerate(sorted(table.get_children(), key=key, reverse=reverse)):
            table.move(item, '', position)
            table.item(item, tags=('stripe',) if position % 2 else ())
        table.sort_column, table.sort_reverse = column, reverse

    def select_category(self, _=None):
        selection = self.navigation.selection()
        if selection:
            self.choose_category(selection[0])

    def choose_category(self, category):
        if category not in self.primary_categories:
            selected = self.navigation.selection()
            if selected:
                self.navigation.selection_remove(*selected)
        self.category.set(category)
        self.refresh()

    def select_drive(self, _=None):
        selection = self.drives.selection()
        if selection:
            index = self.drives.index(selection[0])
            label = self.drive_labels[index]
            if label != self.drive.get():
                self.drive.set(label)
                self.refresh()

    def current_table(self):
        return (self.catalog, self.matches, self.organized)[self.tabs.index('current')]

    def selected_entries(self):
        table = self.current_table()
        if table is self.catalog and self.inventory_view.get() == "Covers":
            selected = self.show_inspector.selection() if self.grid_view.current_show else [self.grid_view.selected_item]
        else:
            selected = table.selection()
        return [table.entries[item] for item in selected if item in table.entries]

    def selected_entry(self):
        entries = self.selected_entries()
        return entries[0] if len(entries) == 1 else None

    def active_show(self):
        if self.current_table() is self.catalog and self.inventory_view.get() == "Covers":
            return self.grid_view.current_show
        return None

    def update_inspector(self):
        show = self.active_show()
        if show:
            extra = self.show_details.get(show.key) if show.key in self.grid_view.collection_details else None
            self.show_inspector.set_show(show, self.busy, extra)
        self.render_selected_file()

    def render_inspector_text(self, *_):
        box = self.inspector_description
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", self.inspector_text.get())
        box.configure(state="disabled")

    def episode_selection_changed(self):
        self.render_selected_file()
        table = self.show_inspector.table
        selected = table.selection()
        if len(selected) == 1 and table.winfo_ismapped():
            row = table.bbox(selected[0])
            if row:
                y = (self.show_inspector.winfo_y() + table.winfo_rooty()
                     - self.show_inspector.winfo_rooty() + row[1])
                self.grid_view.reveal_episode_range(y, row[3])

    def render_selected_file(self):
        show = self.active_show()
        entries = self.selected_entries()
        entry = entries[0] if len(entries) == 1 else None
        self.inspector_caption.set("SELECTED EPISODE" if show and entry else "SELECTED FILE")
        self.inspector_art.configure(image='')
        self.inspector_art.image = None
        self.edit_button.configure(text="File Info…" if len(entries) < 2 else f"File Info for {len(entries)} files…",
                                   state="normal" if entries and not self.busy else "disabled")
        self.copy_button.configure(state="normal" if entries and not self.busy else "disabled")
        self.trash_button.configure(state="normal" if entry and not self.busy else "disabled")
        self.lookup_button.configure(state='normal' if entry and not self.busy and entry[2] in {'Movies & videos', 'TV shows'} else 'disabled')
        if len(entries) > 1:
            self.inspector_title.set(f"{len(entries)} files selected")
            self.inspector_text.set("Edit shared fields or copy the selected files. Original metadata is not changed.")
            return
        if not entry:
            self.inspector_title.set('Select an episode' if show else 'Select a file')
            self.inspector_text.set('Episode details appear here.' if show else 'Artwork and metadata appear here.')
            return
        label, relative, category, resolution, size = entry
        _, details = self.repository.file_details(label, relative)
        fields = json.loads(details['fields']) if details else {}
        values = visible_metadata(relative, fields, category)
        if show:
            selected_cover = next((cover for _, cover in self.show_inspector.visible_covers.values()
                                   if cover.drive == label and cover.path == relative), None)
            self.inspector_title.set(selected_cover.title if selected_cover else (values.get("Title") or relative))
            lines = [f"Show: {show.title}"]
            for tag in ("Season", "Episode", "Duration", "Date", "Genre", "Dimensions", "Metadata source"):
                value = values.get(tag)
                if value or tag in {"Season", "Episode", "Duration"}:
                    lines.append(f"{tag}: {value or 'Not available'}")
            if overview := values.get("Overview"):
                lines.extend(("", str(overview)))
            lines.extend(("", f"Drive: {label}", f"Size: {size}", relative))
        else:
            self.inspector_title.set(values.get("Title") or Path(relative).name)
            lines = [category, f"Drive: {label}", f"Size: {size}"]
            for tag in ("Show", "Season", "Episode", "Genre", "Date", "Duration", "Dimensions", "Metadata source"):
                if values.get(tag):
                    lines.append(f"{tag}: {values[tag]}")
            lines.extend(("", relative))
        self.inspector_text.set("\n".join(lines))
        if details and details['artwork']:
            try:
                image = tk.PhotoImage(master=self.window, data=details['artwork'], format='png')
                factor = max(1, (max(image.width(), image.height()) + 190) // 191)
                self.inspector_art.image = image.subsample(factor)
                self.inspector_art.configure(image=self.inspector_art.image)
            except tk.TclError:
                pass

    def fetch_show_metadata(self):
        show = self.active_show()
        if show and not (self.busy or self.copying or self.organizing):
            from app.ui.show_episode_lookup import open_show_episode_lookup
            open_show_episode_lookup(self.window, self.service, show, self.refresh)

    def lookup_show_info(self):
        show = self.active_show()
        if (show and self.grid_view.supports_show_info(show)
                and not (self.busy or self.copying or self.organizing)):
            from app.ui.show_episode_lookup import open_show_episode_lookup

            def saved():
                self.refresh()
                self.status.set("Show information updated from TVmaze. Episodes were not changed.")

            open_show_episode_lookup(self.window, self.service, show, saved, show_only=True)

    def edit_show(self, group):
        if self.busy:
            return
        try:
            saved = self.show_details.get(group.key)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Show information unavailable", str(error), parent=self.window)
            return

        def save(details, artwork):
            self.show_details.save(group.key, details, artwork=artwork)
            self.refresh()
            self.status.set("Show information updated. Episode files were not changed.")

        open_show_editor(self.window, saved, group.title, save)

    def edit_selected(self, entry=None):
        entry = entry or self.selected_entry()
        if entry is not None and not self.busy:
            label, relative, category, _, _ = entry
            _, details = self.repository.file_details(label, relative)
            fields = json.loads(details['fields']) if details else {}
            def save(updates, artwork):
                save_file_info(self.service.database, label, relative, updates, artwork=artwork)
                self.refresh()
                self.status.set('Catalog metadata updated.')
            edit_metadata(self.window, label, relative, category, fields, save,
                          artwork=details["artwork"] if details else None)

    def lookup_selected(self, entry=None):
        entry = entry or self.selected_entry()
        if not entry or self.busy or entry[2] not in {'Movies & videos', 'TV shows'}:
            return
        label, relative, category, _, _ = entry
        _, details = self.repository.file_details(label, relative)
        fields = json.loads(details['fields']) if details else {}
        def save(tags, artwork):
            self.service.save_online_metadata(label, relative, tags, artwork)
            self.refresh()
            self.status.set('Online metadata saved to the offline catalog.')
        open_lookup(self.window, self.service, category, relative, fields, save,
                    lambda: self._tmdb_token, lambda value: setattr(self, '_tmdb_token', value),
                    saved_credentials=lambda: self.connections.read("tmdb"))

    def trash_selected(self, entry=None):
        entry = entry or self.selected_entry()
        if entry is None or self.busy:
            return
        label, relative, _, _, _ = entry
        root = self.repository.drive_root(label)
        if root is None:
            return
        if not messagebox.askyesno('Move file to Trash?', f'Move this file to your system Trash / Recycle Bin?\n\n{Path(root) / relative}\n\nIt will also be removed from the catalog. No permanent deletion will be attempted.', parent=self.window):
            return
        try:
            self.service.trash_file(label, relative)
        except (OSError, ValueError, sqlite3.Error) as error:
            messagebox.showerror('Unable to move file to Trash', str(error), parent=self.window)
            return
        selected = self.drive.get()
        self.load_drives(selected)
        self.refresh()
        self.status.set('File moved to Trash; catalog updated.')

    def show_file(self, event):
        table = event.widget
        item = table.identify_row(event.y)
        if item:
            table.selection_set(item)
            self.show_selected()

    def show_selected(self):
        self.edit_selection()

    def show_location(self):
        entry = self.selected_entry()
        if entry is None:
            return
        label, relative, category, resolution, size = entry
        drive, details = self.repository.file_details(label, relative)
        if drive is None:
            self.refresh()
            return
        information = (f"Drive: {label}\nLast scanned: {drive['scanned']}\n"
                       f"File type: {category}\nSize: {size}\nResolution: {resolution}")
        panel = tk.Toplevel(self.window)
        panel.title("Catalog entry")
        panel.transient(self.window)
        content = ttk.Frame(panel, padding=16)
        content.pack(fill="both", expand=True)
        if details and details["artwork"]:
            image = tk.PhotoImage(master=panel, data=details["artwork"], format="png")
            preview = ttk.Label(content, image=image)
            preview.image = image
            preview.pack(anchor="w", pady=(0, 12))
        if details:
            fields = json.loads(details["fields"])
            information += "\n" + "\n".join(f"{key}: {value}" for key, value in fields.items())
        ttk.Label(content, text=str(Path(drive["root"]) / relative), wraplength=520,
                  font=("TkDefaultFont", 11, "bold")).pack(anchor="w", pady=(0, 8))
        detail_text = tk.Text(content, wrap="word", height=15, width=63)
        detail_text.insert("1.0", information)
        detail_text.configure(state="disabled")
        detail_text.pack(fill="both", expand=True)
        buttons = ttk.Frame(content)
        buttons.pack(fill='x', pady=(12, 0))
        ttk.Button(buttons, text='Close', command=panel.destroy).pack(side='right')
        if not self.busy:
            ttk.Button(buttons, text='Edit metadata', command=lambda: (panel.destroy(), self.edit_selected(entry))).pack(side='left', padx=(0, 6))
            if category in {'Movies & videos', 'TV shows'}:
                ttk.Button(buttons, text='Look up online', command=lambda: (panel.destroy(), self.lookup_selected(entry))).pack(side='left', padx=(0, 6))
            ttk.Button(buttons, text='Move to Trash', command=lambda: (panel.destroy(), self.trash_selected(entry)), style='Danger.TButton').pack(side='left')
        panel.bind("<Escape>", lambda _: panel.destroy())

    def load_drives(self, selected=None):
        labels, total, size = self.repository.summary()
        self.drive_labels = ["All drives", *labels]
        self.drives.delete(*self.drives.get_children())
        selected = selected if selected in labels else "All drives"
        self.drive.set(selected)
        for label in self.drive_labels:
            item = self.drives.insert("", "end", text=f"  {label}", image=self.icons["drive"])
            if label == selected:
                self.drives.selection_set(item)
        self.summary.set(f"{len(labels):,} drives  |  {total:,} files  |  {display_size(size)} cataloged")

    def schedule_refresh(self, *_):
        if self.search_timer is not None:
            self.window.after_cancel(self.search_timer)
        self.search_timer = self.window.after(200, self.run_scheduled_refresh)

    def run_scheduled_refresh(self):
        self.search_timer = None
        self.refresh()

    def refresh(self):
        selected = self.drive.get()
        self.rescan.configure(state="normal" if selected != "All drives" and not self.busy else "disabled")
        search = self.search.get().strip().casefold()
        drive = "" if selected == "All drives" else selected
        self.organize.configure(state="normal" if selected != "All drives" and not self.busy else "disabled")
        tab = self.tabs.index("current")
        reviewing = tab == 1
        organized = tab == 2
        table = self.matches if reviewing else self.organized if organized else self.catalog
        table.delete(*table.get_children())
        table.entries.clear()
        category = self.category.get()
        extra_cols = CATEGORY_COLUMNS.get(category, []) if not reviewing else []
        showing_covers = not reviewing and not organized and self.inventory_view.get() == "Covers"
        columns = table.base_columns + extra_cols
        if not showing_covers:
            names = tuple(name for name, _ in columns)
            table.configure(displaycolumns="#all")
            table.configure(columns=names)
            for name, width in columns:
                title = 'TV show' if name == 'Show' else ('Release date' if name == 'Date' else name)
                table.heading(name, text=title, command=lambda column=name: self.sort_table(table, column))
                table.column(name, width=min(width, 300) if extra_cols and name == 'Path on drive' else width, stretch=name == 'Path on drive')
            display_cols = list(names)
            if extra_cols:
                keys = [name for name, _ in extra_cols]
                display_cols = [name for name in display_cols if name not in keys]
                insert_at = display_cols.index('Path on drive')
                display_cols[insert_at:insert_at] = keys
            table.configure(displaycolumns=display_cols)
        rows = self.repository.search(search, drive, category, reviewing=reviewing, organized=organized)
        covers = []
        for position, row in enumerate(rows[:2000]):
            entry = (row["drive"], row["path"], content_type(row["path"], row["root"], row["fields"]),
                     row["resolution"], display_size(row["size"]))
            values = (entry[2], entry[0], entry[1], entry[3], entry[4]) if organized else entry
            if reviewing:
                key = row["match_key"].split(":", 1)[1].replace("|", " ").strip()
                hint = "Compare copies"
                if row["lowest"] < row["best"] and row["quality"]:
                    if row["quality"] == row["best"]:
                        hint = "Higher resolution"
                    else:
                        hint = "Review for removal"
                values = (key, entry[0], entry[1], entry[3], entry[4], hint)
            if showing_covers or extra_cols:
                tags = visible_metadata(row['path'], json.loads(row['fields']) if row['fields'] else {}, entry[2])
                if extra_cols and not showing_covers:
                    values = (*values, *(tags.get(name, '') for name, _ in extra_cols))
            # Covers and the inline episode inspector need entry IDs, not a hidden Tk row.
            item = f"cover-{position}" if showing_covers else table.insert(
                "", "end", values=values, tags=("stripe",) if position % 2 else ()
            )
            table.entries[item] = entry
            if showing_covers:
                title = tags.get("Title") or Path(entry[1]).stem
                if entry[2] == "TV shows":
                    title = episode_title(entry[1], title, tags.get("Episode"))
                covers.append(Cover(
                    item, entry[0], entry[1], title, row["size"],
                    category=entry[2], show=str(tags.get("Show") or ""),
                    season=str(tags.get("Season") or ""), episode=str(tags.get("Episode") or ""),
                    has_artwork=bool(row["has_artwork"]),
                    technical=technical_tags(entry[1], tags) if entry[2] == "TV shows" else (),
                    year=release_year(tags.get("Date")),
                    director=str(tags.get("Director") or ""),
                ))
        if showing_covers:
            self.grid_view.set_results(covers)
        name = self.category_titles.get(category, category) if tab == 0 else ("", "Duplicate review", "Organized view")[tab]
        self.library_title.configure(text=name)
        if showing_covers:
            count = len(self.grid_view.covers)
            noun = "shows" if category == "TV shows" and all(isinstance(card, ShowGroup) for card in self.grid_view.covers) else "items"
            scope = f"across {len(self.drive_labels) - 1} cataloged drives" if selected == "All drives" else f"on {selected}"
            self.visible_summary.set(f"{count:,} {noun} {scope}")
        else:
            self.visible_summary.set(f"{min(len(rows), 2000):,} files  /  {selected}")
        self.grid_view.sort_control.state(["!disabled"] if showing_covers else ["disabled"])
        self.update_inspector()
        if not self.busy:
            if reviewing:
                status = "Filename matches only. Check editions, audio, subtitles and playback before removing a copy."
            elif organized:
                status = "Grouped by category — no files are moved. Available offline."
            elif showing_covers:
                status = f"{selected}  /  {count:,} {noun}"
            else:
                status = "Double-click a file to see its saved location. Drive catalogs stay available offline."
            if len(rows) > 2000:
                status = "Showing the first 2,000 rows. Narrow the search for more. " + status
            self.status.set(status)

    def update_dependency_button(self):
        missing = self.service.missing_media_tools()
        text = 'Install optional tools' if missing else 'Tools ready'
        self.dependencies.configure(text=text, state='normal' if missing and not self.busy else 'disabled')

    def install_media_tools(self):
        missing = self.service.missing_media_tools()
        if not missing or not messagebox.askyesno('Install media tools',
                'Install ' + ', '.join(missing) + '? This may download software.', parent=self.window):
            return
        self.busy = True
        self.add.configure(state='disabled')
        self.refresh()
        self.update_dependency_button()
        self.status.set('Preparing optional tools…')
        def progress(text):
            self.status.set(text)

        def complete(result):
            kind, value = result
            problems = [str(value)] if kind == 'error' else value
            self.finish_job()
            if problems or self.service.missing_media_tools():
                messagebox.showwarning('Media setup', '\n'.join(problems) or 'Restart Drive Catalog to detect newly installed tools.', parent=self.window)
            else:
                messagebox.showinfo('Media setup', 'Media tools installed. Rescan to collect metadata and artwork.', parent=self.window)

        self.start_job(self.service.install_media_tools, progress, complete)

    def organize_drive(self):
        label = self.drive.get()
        try:
            root, moves, skipped = self.service.preview_organization(label)
        except (OSError, ValueError, sqlite3.Error) as error:
            messagebox.showerror('Cannot organize', str(error), parent=self.window)
            return
        panel = tk.Toplevel(self.window)
        panel.title('Preview file organization')
        panel.geometry('920x530')
        panel.transient(self.window)
        panel.grab_set()
        area = ttk.Frame(panel, padding=14)
        area.pack(fill='both', expand=True)
        ttk.Label(area, text=f'{label} — {len(moves):,} proposed moves, {len(skipped):,} conflicts or companions skipped', wraplength=850).pack(anchor='w')
        ttk.Label(area, text='Recognized loose files and single-category folders are organized. Multi-file folders stay together; a single-file folder is flattened and removed only when empty. Music, conflicts, and mixed folders are left alone.', wraplength=850).pack(anchor='w', pady=8)
        list_area = ttk.Frame(area)
        list_area.pack(fill='both', expand=True)
        table = ttk.Treeview(list_area, columns=('source', 'destination'), show='headings')
        for column, title in [('source', 'Source'), ('destination', 'Proposed destination / reason skipped')]:
            table.heading(column, text=title)
            table.column(column, width=410)
        scroll = ttk.Scrollbar(list_area, command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        table.pack(side='left', fill='both', expand=True)
        for move in moves:
            table.insert('', 'end', values=(move.source, move.destination + (f'  [folder: {len(move.members)} files]' if move.directory else '  [remove empty source folder]' if move.cleanup_dir else '')))
        for source, reason in skipped:
            table.insert('', 'end', values=(source, 'SKIPPED: ' + reason))
        buttons = ttk.Frame(area)
        buttons.pack(fill='x', pady=(8, 0))
        ttk.Button(buttons, text='Cancel', command=panel.destroy).pack(side='right')

        def confirm():
            if not messagebox.askyesno('Move files on disk?', f'Apply {len(moves):,} file or folder moves on {root}? Successful moves remove the old paths. Existing destinations are never overwritten.', parent=panel):
                return
            panel.destroy()
            self.organizing = True
            self.busy = True
            self.add.configure(state='disabled')
            self.refresh()
            self.update_dependency_button()
            self.status.set('Organizing files…')
            def report(count, path):
                self.status.set(f'Organizing {label}… {count:,} / {len(moves):,} moved\nCurrent file: {path}')

            def complete(result):
                kind, value = result
                moved, failures = value if kind == 'complete' else (0, [('Organization stopped', str(value))])
                self.organizing = False
                self.finish_job(label)
                self.status.set(f'Organization complete: {moved:,} moved, {len(failures):,} failed, {len(skipped):,} skipped.')
                self.show_move_results(label, moves, skipped, moved, failures)

            self.start_job(lambda progress: self.service.organize_drive(label, root, moves, progress), report, complete)

        ttk.Button(buttons, text=f'Apply {len(moves):,} moves…', command=confirm, state='normal' if moves else 'disabled', style='Primary.TButton').pack(side='right', padx=8)

    def show_move_results(self, label, moves, skipped, moved, failures):
        panel = tk.Toplevel(self.window)
        panel.title('Organization results')
        panel.geometry('950x490')
        panel.transient(self.window)
        frame = ttk.Frame(panel, padding=14)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text=f'{label}: {moved:,} moves succeeded  •  {len(failures):,} failed  •  {len(skipped):,} skipped', font=('TkDefaultFont', 14, 'bold')).pack(anchor='w')
        ttk.Label(frame, text='Successful moves remove the source path. Skipped or failed files remain in their original location.', wraplength=880).pack(anchor='w', pady=8)
        log = tk.Text(frame, wrap='word', height=16)
        log.pack(fill='both', expand=True)
        failed_paths = {path for path, _ in failures}
        if moved:
            for move in moves:
                if move.source not in failed_paths:
                    log.insert('end', f'MOVED  {move.source} → {move.destination}\n')
        for path, reason in failures:
            log.insert('end', f'FAILED  {path}: {reason}\n')
        for path, reason in skipped:
            log.insert('end', f'SKIPPED  {path}: {reason}\n')
        log.configure(state='disabled')
        ttk.Button(frame, text='Close', command=panel.destroy).pack(anchor='e', pady=(8, 0))

    def manage_drive_labels(self):
        def renamed(previous, label):
            self.load_drives(label if self.drive.get() == previous else self.drive.get())
            self.refresh()

        def show_files(label):
            self.load_drives(label)
            self.search.set("")
            self.navigation.selection_set("All types")
            self.tabs.select(0)
            self.choose_category("All types")

        return open_drive_registry(self.window, self.drive_registry, renamed, show_files,
                                   display_size, lambda: not (self.busy or self.copying or self.organizing))

    def add_drive(self):
        label = DriveLabelDialog(self.window, self.drive_labels).result
        if label:
            self.choose_folder(label)

    def rescan_drive(self):
        self.choose_folder(self.drive.get(), replace=True)

    def choose_folder(self, label, replace=False):
        previous = None
        if replace:
            previous = self.repository.drive_root(label)
            if previous is None:
                self.refresh()
                return
        options = {"initialdir": previous} if previous and Path(previous).is_dir() else {}
        folder = filedialog.askdirectory(title=f"Select the root folder for {label}",
                                          parent=self.window, **options)
        if not folder:
            return
        root = Path(folder).resolve()
        if replace and Path(previous) != root and not messagebox.askyesno(
            "Update drive location",
            f"Replace the saved inventory for {label} with a scan of this folder?\n\n{root}",
            parent=self.window
        ):
            return
        self.busy = True
        self.add.configure(state="disabled")
        self.rescan.configure(state="disabled")
        self.organize.configure(state="disabled")
        self.update_inspector()
        self.update_dependency_button()
        self.scan_progress.configure(mode="indeterminate")
        self.scan_progress.pack(fill="x", before=self.status_label, pady=(0, 5))
        self.scan_progress.start(12)
        self.status.set(f"Counting files on {label}…")
        def report(count, relative, total):
            if total is not None:
                self.scan_progress.stop()
                percent = min(99, int(100 * count / total)) if total else 0
                self.scan_progress.configure(mode='determinate', value=percent)
                self.status.set(f"Scanning {label}… {percent}% • {count:,} / {total:,} files processed\nCurrent file: {relative or 'Starting scan…'}")

        def complete(result):
            kind, value = result
            self.scan_progress.stop()
            self.scan_progress.pack_forget()
            self.finish_job(label if kind == 'complete' else None)
            if kind == 'complete':
                self.status.set(f"100% — Scanned {value:,} files on {label}. Select All drives to search the entire catalog.")
            else:
                self.status.set(f"Scan stopped on {label}. The previous catalog was preserved.")
                messagebox.showerror('Scan stopped', f'{value}\n\nThe previous catalog was preserved.', parent=self.window)

        self.start_job(lambda progress: self.service.scan_drive(label, root, progress, replace), report, complete)

    def start_job(self, work, on_progress, on_complete):
        self.job = BackgroundJob(work)

        def poll():
            latest, result = self.job.poll()
            if latest is not None:
                on_progress(*latest)
            if result is None:
                self.window.after(100, poll)
            else:
                on_complete(result)

        self.window.after(100, poll)

    def finish_job(self, label=None):
        self.job = None
        self.busy = False
        self.add.configure(state='normal')
        if label is not None:
            self.load_drives(label)
        self.refresh()
        self.update_dependency_button()

    def close(self):
        if self.copying:
            messagebox.showinfo("Copy in progress", "Wait for the file copies to finish before quitting.", parent=self.window)
            return
        if self.organizing:
            messagebox.showinfo("Organization in progress", "Wait for the file moves to finish before quitting.", parent=self.window)
            return
        if self.busy and not messagebox.askyesno(
            "Scan in progress", "Quit and discard the unfinished scan?", parent=self.window
        ):
            return
        if self.search_timer is not None:
            self.window.after_cancel(self.search_timer)
            self.search_timer = None
        self.window.destroy()
