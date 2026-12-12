"""GUI entry point for Drive Catalog."""
import json
import sqlite3
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from app.domain.classification import LIBRARY_CATEGORIES, content_type
from app.application.service import CatalogService
from app.application.jobs import BackgroundJob
from app.domain.metadata import CATEGORY_COLUMNS, visible_metadata
from app.ui.cover_grid import Cover, CoverGrid
from app.ui.library_style import configure_library_style
from app.ui.metadata_editor import edit_metadata
from app.ui.online_lookup import open_lookup

def display_size(size):
    amount = float(size)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if amount < 1024 or unit == "PiB":
            return f"{size} B" if unit == "B" else f"{amount:,.1f} {unit}"
        amount /= 1024


class Catalog:
    def __init__(self, window, database, service=None):
        self.window = window
        self.service = service if service is not None else CatalogService(database)
        self.repository = self.service.repository
        self.job = None
        self._tmdb_token = ""
        self.organizing = False
        self.busy = False
        self.search_timer = None
        window.title("Drive Catalog")
        icon_path = Path(__file__).resolve().parents[1] / "assets" / "drive_catalog.png"
        if icon_path.is_file():
            self.app_icon = tk.PhotoImage(master=window, file=str(icon_path))
            window.iconphoto(True, self.app_icon)
        window.geometry("1380x760")
        window.minsize(900, 520)
        window.protocol("WM_DELETE_WINDOW", self.close)
        configure_library_style(ttk.Style(window))
        main = ttk.Frame(window, padding=(14, 10), style="Library.TFrame")
        main.pack(fill="both", expand=True)
        toolbar = ttk.Frame(main, style="Library.TFrame")
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="Drive Catalog", style="Library.Title.TLabel").pack(side="left")
        self.search = tk.StringVar()
        self.search_entry = ttk.Entry(toolbar, textvariable=self.search, width=28)
        self.search_entry.pack(side="right")
        ttk.Label(toolbar, text="Search library", style="Library.TLabel").pack(side="right", padx=8)
        self.search.trace_add("write", self.schedule_refresh)
        for shortcut in ("<Control-f>", "<Command-f>") if window.tk.call("tk", "windowingsystem") == "aqua" else ("<Control-f>",):
            window.bind(shortcut, self.focus_search)
        self.search_entry.bind("<Escape>", lambda _: self.search.set(""))
        self.summary = tk.StringVar()
        ttk.Label(main, textvariable=self.summary, style="Library.Hint.TLabel").pack(anchor="w", pady=(1, 6))
        ttk.Separator(main).pack(fill="x")
        filters = ttk.Frame(main, style="Library.TFrame")
        filters.pack(fill="x", pady=(8, 0))
        self.category = tk.StringVar(value="All types")
        self.library_title = ttk.Label(filters, text="All types", style="Library.Section.TLabel")
        self.library_title.pack(side="left")
        self.organize = ttk.Button(filters, text="Organize files on drive", command=self.organize_drive)
        self.organize.pack(side="right")
        self.dependencies = ttk.Button(filters, command=self.install_media_tools)
        self.dependencies.pack(side="right", padx=8)
        self.update_dependency_button()
        footer = ttk.Frame(main, style="Library.TFrame")
        footer.pack(side="bottom", fill="x")
        self.scan_progress = ttk.Progressbar(footer, maximum=100, mode="determinate")
        self.scan_progress.pack(fill="x", pady=(0, 5))
        self.scan_progress.pack_forget()
        self.status = tk.StringVar()
        self.status_label = ttk.Label(footer, textvariable=self.status, wraplength=820, style="Library.Hint.TLabel")
        self.status_label.pack(anchor="w")
        body = ttk.Panedwindow(main, orient='horizontal')
        body.pack(fill='both', expand=True, pady=(12, 8))
        sidebar = ttk.Frame(body, padding=(10, 8), style="Source.TFrame")
        body.add(sidebar, weight=0)
        ttk.Label(sidebar, text="LIBRARY", style="Source.Caption.TLabel").pack(anchor="w", pady=(0, 6))
        self.navigation = ttk.Treeview(sidebar, show="tree", selectmode="browse",
                                       height=len(LIBRARY_CATEGORIES), style="Source.Treeview")
        self.navigation.column("#0", width=155, stretch=False)
        for category in LIBRARY_CATEGORIES:
            self.navigation.insert("", "end", iid=category, text=category)
        self.navigation.pack(fill="x")
        self.navigation.selection_set("All types")
        self.navigation.bind("<<TreeviewSelect>>", self.select_category)
        ttk.Separator(sidebar).pack(fill="x", pady=6)
        ttk.Label(sidebar, text="DEVICES", style="Source.Caption.TLabel").pack(anchor="w", pady=(0, 5))
        self.drive = tk.StringVar()
        self.drives = ttk.Combobox(sidebar, textvariable=self.drive, state="readonly", width=17)
        self.drives.pack(fill="x")
        self.drives.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        self.add = ttk.Button(sidebar, text="Add drive", command=self.add_drive)
        self.add.pack(fill="x", pady=(6, 3))
        self.rescan = ttk.Button(sidebar, text="Rescan drive", command=self.rescan_drive)
        self.rescan.pack(fill="x")
        library = ttk.Frame(body)
        body.add(library, weight=4)
        self.tabs = ttk.Notebook(library)
        self.tabs.pack(fill='both', expand=True)
        inspector = ttk.Frame(body, padding=(12, 10), style="Inspector.TFrame")
        body.add(inspector, weight=0)
        ttk.Label(inspector, text="SELECTED FILE", style="Inspector.Caption.TLabel").pack(anchor='w', pady=(0, 8))
        self.trash_button = ttk.Button(inspector, text='Move to Trash', command=self.trash_selected, state='disabled')
        self.trash_button.pack(side="bottom", fill='x', pady=3)
        self.lookup_button = ttk.Button(inspector, text='Look up online', command=self.lookup_selected, state='disabled')
        self.lookup_button.pack(side="bottom", fill='x', pady=3)
        self.edit_button = ttk.Button(inspector, text='Edit metadata', command=self.edit_selected, state='disabled')
        self.edit_button.pack(side="bottom", fill='x', pady=3)
        self.detail_button = ttk.Button(inspector, text='File details', command=self.show_selected, state='disabled')
        self.detail_button.pack(side="bottom", fill='x', pady=3)
        self.inspector_art = ttk.Label(inspector, style="Inspector.TLabel")
        self.inspector_art.pack(anchor='center', pady=(4, 12))
        self.inspector_title = tk.StringVar(value='Select a file')
        ttk.Label(inspector, textvariable=self.inspector_title, wraplength=190, style="Inspector.Title.TLabel").pack(anchor='w')
        self.inspector_text = tk.StringVar(value='Artwork and metadata appear here.')
        ttk.Label(inspector, textvariable=self.inspector_text, wraplength=190, justify="left", style="Inspector.TLabel").pack(anchor='w', pady=10)
        self.inventory_view = tk.StringVar(value="Covers")
        self.catalog = self.table("Inventory", [
            ("Drive", 120), ("Path on drive", 530), ("File type", 125),
            ("Resolution", 90), ("Size", 85)])
        self.matches = self.table("Duplicate review", [
            ("Likely match", 290), ("Drive", 110), ("Path on drive", 320),
            ("Resolution", 85), ("Size", 85), ("Review", 150)])
        self.organized = self.table("Organized view", [("Category", 150), ("Drive", 120), ("Path on drive", 530), ("Resolution", 90), ("Size", 85)])
        self.tabs.bind("<<NotebookTabChanged>>", lambda _: self.refresh())
        self.load_drives()
        self.refresh()

    def table(self, title, columns):
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text=title)
        content = frame
        if title == "Inventory":
            switcher = ttk.Frame(frame, style="Inspector.TFrame", padding=(8, 4))
            switcher.pack(fill="x")
            for view in ("Covers", "List"):
                ttk.Radiobutton(switcher, text=view, value=view, variable=self.inventory_view,
                                command=self.change_inventory_view).pack(side="left", padx=(0, 8))
            self.grid_view = CoverGrid(frame, self.repository.cover_artwork,
                                       self.update_inspector, self.show_selected)
            self.grid_view.pack(fill="both", expand=True)
            content = ttk.Frame(frame)
            self.list_frame = content
        table = ttk.Treeview(content, columns=tuple(label for label, _ in columns),
                             show="headings", style="Library.Treeview")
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
        return table

    def focus_search(self, _=None):
        self.search_entry.focus_set()
        self.search_entry.selection_range(0, "end")
        return "break"

    def change_inventory_view(self):
        grid = self.inventory_view.get() == "Covers"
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
            self.category.set(selection[0])
            self.library_title.configure(text=selection[0])
            self.refresh()

    def current_table(self):
        return (self.catalog, self.matches, self.organized)[self.tabs.index('current')]

    def selected_entry(self):
        table = self.current_table()
        if table is self.catalog and self.inventory_view.get() == "Covers":
            return table.entries.get(self.grid_view.selected_item)
        selection = table.selection()
        return table.entries.get(selection[0]) if selection else None

    def update_inspector(self):
        entry = self.selected_entry()
        self.inspector_art.configure(image='')
        self.inspector_art.image = None
        for button in (self.detail_button, self.edit_button, self.trash_button):
            button.configure(state='normal' if entry and not self.busy else 'disabled')
        self.lookup_button.configure(state='normal' if entry and not self.busy and entry[2] in {'Movies & videos', 'TV shows'} else 'disabled')
        if not entry:
            self.inspector_title.set('Select a file')
            self.inspector_text.set('Artwork and metadata appear here.')
            return
        label, relative, category, resolution, size = entry
        _, details = self.repository.file_details(label, relative)
        fields = json.loads(details['fields']) if details else {}
        values = visible_metadata(relative, fields, category)
        self.inspector_title.set(values.get('Title') or Path(relative).name)
        lines = [category, f'Drive: {label}', f'Size: {size}']
        for tag in ('Show', 'Season', 'Episode', 'Genre', 'Date', 'Duration', 'Dimensions', 'Metadata source'):
            if values.get(tag):
                lines.append(f'{tag}: {values[tag]}')
        self.inspector_text.set('\n'.join(lines) + '\n\n' + relative)
        if details and details['artwork']:
            try:
                image = tk.PhotoImage(master=self.window, data=details['artwork'], format='png')
                factor = max(1, (max(image.width(), image.height()) + 190) // 191)
                self.inspector_art.image = image.subsample(factor)
                self.inspector_art.configure(image=self.inspector_art.image)
            except tk.TclError:
                pass

    def edit_selected(self, entry=None):
        entry = entry or self.selected_entry()
        if entry is not None and not self.busy:
            label, relative, category, _, _ = entry
            _, details = self.repository.file_details(label, relative)
            fields = json.loads(details['fields']) if details else {}
            def save(updates):
                self.service.update_metadata(label, relative, updates)
                self.refresh()
                self.status.set('Catalog metadata updated.')
            edit_metadata(self.window, label, relative, category, fields, save)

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
                    lambda: self._tmdb_token, lambda value: setattr(self, '_tmdb_token', value))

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
            ttk.Button(buttons, text='Move to Trash', command=lambda: (panel.destroy(), self.trash_selected(entry))).pack(side='left')
        panel.bind("<Escape>", lambda _: panel.destroy())

    def load_drives(self, selected=None):
        labels, total, size = self.repository.summary()
        self.drives["values"] = ["All drives", *labels]
        self.drive.set(selected if selected in labels else "All drives")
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
        columns = table.base_columns + extra_cols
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
        showing_covers = not reviewing and not organized and self.inventory_view.get() == "Covers"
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
            if extra_cols or showing_covers:
                tags = visible_metadata(row['path'], json.loads(row['fields']) if row['fields'] else {}, entry[2])
                if extra_cols:
                    values = (*values, *(tags.get(name, '') for name, _ in extra_cols))
            item = table.insert("", "end", values=values, tags=("stripe",) if position % 2 else ())
            table.entries[item] = entry
            if showing_covers:
                covers.append(Cover(item, entry[0], entry[1], tags.get("Title") or Path(entry[1]).stem, row["size"]))
        if showing_covers:
            self.grid_view.set_results(covers)
        self.update_inspector()
        if not self.busy:
            if reviewing:
                status = "Filename matches only. Check editions, audio, subtitles and playback before removing a copy."
            elif organized:
                status = "Grouped by category — no files are moved. Available offline."
            elif showing_covers:
                status = "Select a cover for details or online lookup. Double-click to see its saved location."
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

        ttk.Button(buttons, text=f'Apply {len(moves):,} moves…', command=confirm, state='normal' if moves else 'disabled').pack(side='right', padx=8)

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

    def add_drive(self):
        label = simpledialog.askstring("Add drive", "Name this drive so you can identify it later.",
                                      parent=self.window)
        if not label or not label.strip():
            return
        label = label.strip()
        if any(label.casefold() == value.casefold() for value in self.drives["values"]):
            messagebox.showerror("Name already used", "Choose a unique drive name.", parent=self.window)
            return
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
        if self.organizing:
            messagebox.showinfo("Organization in progress", "Wait for the file moves to finish before quitting.", parent=self.window)
            return
        if self.busy and not messagebox.askyesno(
            "Scan in progress", "Quit and discard the unfinished scan?", parent=self.window
        ):
            return
        self.window.destroy()
