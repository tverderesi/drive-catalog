"""GUI entry point for Drive Catalog."""
import json
import queue
import sqlite3
import threading
from contextlib import closing
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from catalog_types import CATEGORIES, content_type
from catalog_data import initialize, open_db
from catalog_scanner import scan
from catalog_organizer import plan_moves, apply_moves
from dependency_setup import missing_dependencies, install_dependencies

def display_size(size):
    amount = float(size)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if amount < 1024 or unit == "PiB":
            return f"{size} B" if unit == "B" else f"{amount:,.1f} {unit}"
        amount /= 1024


class Catalog:
    def __init__(self, window, database):
        self.window = window
        self.database = database
        self.events = queue.Queue()
        self.progress_lock = threading.Lock()
        self.latest_progress = None
        self.organizing = False
        self.busy = False
        self.search_timer = None
        window.title("Drive Catalog")
        window.geometry("1130x650")
        window.minsize(740, 430)
        window.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(window)
        style.configure("Title.TLabel", font=("TkDefaultFont", 21, "bold"))
        style.configure("Treeview", rowheight=28)
        main = ttk.Frame(window, padding=20)
        main.pack(fill="both", expand=True)
        ttk.Label(main, text="Drive Catalog", style="Title.TLabel").pack(anchor="w")
        self.summary = tk.StringVar()
        ttk.Label(main, textvariable=self.summary).pack(anchor="w", pady=(4, 14))
        toolbar = ttk.Frame(main)
        toolbar.pack(fill="x")
        self.add = ttk.Button(toolbar, text="Add drive…", command=self.add_drive)
        self.add.pack(side="left")
        self.rescan = ttk.Button(toolbar, text="Rescan selected drive…", command=self.rescan_drive)
        self.rescan.pack(side="left", padx=8)
        self.drive = tk.StringVar()
        self.drives = ttk.Combobox(toolbar, textvariable=self.drive, state="readonly", width=23)
        self.drives.pack(side="left")
        self.drives.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        self.search = tk.StringVar()
        ttk.Label(toolbar, text="Search").pack(side="left", padx=(20, 6))
        ttk.Entry(toolbar, textvariable=self.search).pack(side="left", fill="x", expand=True)
        self.search.trace_add("write", self.schedule_refresh)
        filters = ttk.Frame(main)
        filters.pack(fill="x", pady=(8, 0))
        ttk.Label(filters, text="File type").pack(side="left", padx=(0, 6))
        self.category = ttk.Combobox(filters, state="readonly", values=CATEGORIES, width=18)
        self.category.current(0)
        self.category.pack(side="left")
        self.category.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        self.organize = ttk.Button(filters, text="Organize files on drive…", command=self.organize_drive)
        self.organize.pack(side="right")
        self.dependencies = ttk.Button(filters, command=self.install_media_tools)
        self.dependencies.pack(side="right", padx=8)
        self.update_dependency_button()
        self.tabs = ttk.Notebook(main)
        self.tabs.pack(fill="both", expand=True, pady=(14, 8))
        self.catalog = self.table("Inventory", [
            ("Drive", 120), ("Path on drive", 530), ("File type", 125),
            ("Resolution", 90), ("Size", 85)])
        self.matches = self.table("Duplicate review", [
            ("Likely match", 290), ("Drive", 110), ("Path on drive", 320),
            ("Resolution", 85), ("Size", 85), ("Review", 150)])
        self.organized = self.table("Organized view", [("Category", 150), ("Drive", 120), ("Path on drive", 530), ("Resolution", 90), ("Size", 85)])
        self.tabs.bind("<<NotebookTabChanged>>", lambda _: self.refresh())
        self.scan_progress = ttk.Progressbar(main, maximum=100, mode="determinate")
        self.scan_progress.pack(fill="x", pady=(0, 5))
        self.scan_progress.pack_forget()
        self.status = tk.StringVar()
        self.status_label = ttk.Label(main, textvariable=self.status, wraplength=1040)
        self.status_label.pack(anchor="w")
        self.load_drives()
        self.refresh()

    def table(self, title, columns):
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text=title)
        table = ttk.Treeview(frame, columns=tuple(label for label, _ in columns), show="headings")
        table.entries = {}
        for label, width in columns:
            table.heading(label, text=label)
            table.column(label, width=width, stretch=label == "Path on drive")
        vertical = ttk.Scrollbar(frame, command=table.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=table.xview)
        table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        table.bind("<Double-1>", self.show_file)
        return table

    def show_file(self, event):
        table = event.widget
        item = table.identify_row(event.y)
        if not item:
            return
        label, relative, category, resolution, size = table.entries[item]
        with closing(open_db(self.database)) as db:
            drive = db.execute("SELECT root, scanned FROM drives WHERE label=?", (label,)).fetchone()
            details = db.execute("SELECT fields, artwork FROM file_details WHERE drive=? AND path=?",
                                 (label, relative)).fetchone()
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
        ttk.Label(content, text=information, wraplength=520).pack(anchor="w")
        ttk.Button(content, text="Close", command=panel.destroy).pack(anchor="e", pady=(12, 0))
        panel.bind("<Escape>", lambda _: panel.destroy())

    def load_drives(self, selected=None):
        with closing(open_db(self.database)) as db:
            labels = [row[0] for row in db.execute("SELECT label FROM drives ORDER BY label COLLATE NOCASE")]
            total, size = db.execute("SELECT COUNT(*), COALESCE(SUM(size), 0) FROM files").fetchone()
        self.drives["values"] = ["All drives", *labels]
        self.drive.set(selected if selected in labels else "All drives")
        self.summary.set(f"{len(labels):,} drives  •  {total:,} files  •  {display_size(size)} cataloged")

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
        match = """(instr(fold(files.path), ?) > 0 OR instr(fold(COALESCE(fields, '')), ?) > 0)
                   AND (? = '' OR files.drive = ?)
                   AND (? = 'All types' OR content_type(files.path, root, fields) = ?)"""
        source = """FROM files JOIN drives ON label = files.drive
                    LEFT JOIN file_details ON (file_details.drive, file_details.path) = (files.drive, files.path)"""
        params = (search, search, drive, drive, category, category)
        with closing(open_db(self.database)) as db:
            if reviewing:
                rows = db.execute(f"""
                    WITH matching_groups AS (
                        SELECT match_key, MAX(quality) AS best, MIN(quality) AS lowest
                        {source}
                        GROUP BY match_key HAVING COUNT(*) > 1
                            AND MAX(CASE WHEN {match} THEN 1 ELSE 0 END) = 1
                    )
                    SELECT files.*, root, fields, best, lowest FROM files
                    JOIN matching_groups USING(match_key) JOIN drives ON label = files.drive
                    LEFT JOIN file_details ON (file_details.drive, file_details.path) = (files.drive, files.path)
                    ORDER BY match_key, quality DESC, files.drive, files.path LIMIT 2001
                """, params).fetchall()
            else:
                order = "content_type(files.path, root, fields), files.drive, files.path" if organized else "files.drive, files.path"
                rows = db.execute(f"""
                    SELECT files.*, root, fields {source} WHERE {match}
                    ORDER BY {order} LIMIT 2001
                """, params).fetchall()
        for row in rows[:2000]:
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
            item = table.insert("", "end", values=values)
            table.entries[item] = entry
        if not self.busy:
            if reviewing:
                status = "Filename matches only. Check editions, audio, subtitles and playback before removing a copy."
            elif organized:
                status = "Grouped by category — no files are moved. Available offline."
            else:
                status = "Double-click a file to see its saved location. Drive catalogs stay available offline."
            if len(rows) > 2000:
                status = "Showing the first 2,000 rows. Narrow the search for more. " + status
            self.status.set(status)

    def update_dependency_button(self):
        missing = missing_dependencies()
        text = 'Install media tools…' if missing else 'Media tools installed ✓'
        self.dependencies.configure(text=text, state='normal' if missing and not self.busy else 'disabled')

    def install_media_tools(self):
        missing = missing_dependencies()
        if not missing or not messagebox.askyesno('Install media tools',
                'Install ' + ', '.join(missing) + '? This may download software.', parent=self.window):
            return
        self.busy = True
        self.add.configure(state='disabled')
        self.refresh()
        self.update_dependency_button()
        self.status.set('Preparing media tools…')
        events = queue.Queue()

        def run():
            try:
                problems = install_dependencies(lambda text: events.put(('status', text)))
            except Exception as error:
                problems = [str(error)]
            events.put(('done', problems))

        def poll():
            while not events.empty():
                kind, value = events.get_nowait()
                if kind == 'status':
                    self.status.set(value)
                else:
                    self.busy = False
                    self.add.configure(state='normal')
                    self.refresh()
                    self.update_dependency_button()
                    missing_now = missing_dependencies()
                    if value or missing_now:
                        messagebox.showwarning('Media setup', '\n'.join(value) or 'Restart Drive Catalog to detect newly installed tools.', parent=self.window)
                    else:
                        messagebox.showinfo('Media setup', 'Media tools installed. Rescan to collect metadata and artwork.', parent=self.window)
                    return
            self.window.after(100, poll)

        threading.Thread(target=run, daemon=True).start()
        self.window.after(100, poll)

    def organize_drive(self):
        label = self.drive.get()
        try:
            root, moves, skipped = plan_moves(self.database, label)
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
        ttk.Label(area, text='Only loose, recognized files at the drive root are moved. Existing folders and companion files are left untouched. Nothing is overwritten or deleted, including duplicates.', wraplength=850).pack(anchor='w', pady=8)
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
            table.insert('', 'end', values=(move.source, move.destination))
        for source, reason in skipped:
            table.insert('', 'end', values=(source, 'SKIPPED: ' + reason))
        buttons = ttk.Frame(area)
        buttons.pack(fill='x', pady=(8, 0))
        ttk.Button(buttons, text='Cancel', command=panel.destroy).pack(side='right')

        def confirm():
            if not messagebox.askyesno('Move files on disk?', f'Move {len(moves):,} files on {root}? Existing paths will change. This action never overwrites files.', parent=panel):
                return
            panel.destroy()
            self.organizing = True
            self.busy = True
            self.add.configure(state='disabled')
            self.refresh()
            self.update_dependency_button()
            self.status.set('Organizing files…')
            events = queue.Queue()

            def run():
                try:
                    result = apply_moves(self.database, label, root, moves, lambda count, path: events.put(('progress', (count, path))))
                except Exception as error:
                    result = (0, [('Organization stopped', str(error))])
                events.put(('done', result))

            def poll():
                while not events.empty():
                    kind, value = events.get_nowait()
                    if kind == 'progress':
                        count, path = value
                        self.status.set(f'Organizing {label}… {count:,} / {len(moves):,} moved\nCurrent file: {path}')
                    else:
                        moved, failures = value
                        self.busy = self.organizing = False
                        self.add.configure(state='normal')
                        self.load_drives(label)
                        self.refresh()
                        self.update_dependency_button()
                        self.status.set(f'Organization complete: {moved:,} moved, {len(failures):,} failed, {len(skipped):,} skipped.')
                        if failures:
                            messagebox.showwarning('Some files were not moved', '\n'.join(f'{path}: {reason}' for path, reason in failures[:10]), parent=self.window)
                        return
                self.window.after(100, poll)

            threading.Thread(target=run, daemon=True).start()
            self.window.after(100, poll)

        ttk.Button(buttons, text=f'Move {len(moves):,} files…', command=confirm, state='normal' if moves else 'disabled').pack(side='right', padx=8)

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
            with closing(open_db(self.database)) as db:
                previous = db.execute("SELECT root FROM drives WHERE label=?", (label,)).fetchone()[0]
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
        self.update_dependency_button()
        self.scan_progress.configure(mode="indeterminate")
        self.scan_progress.pack(fill="x", before=self.status_label, pady=(0, 5))
        self.scan_progress.start(12)
        self.status.set(f"Counting files on {label}…")
        with self.progress_lock:
            self.latest_progress = None

        def report_progress(count, relative, total):
            # Coalesce fast scans to one update per UI poll, without queuing every file.
            with self.progress_lock:
                self.latest_progress = count, relative, total

        def run():
            try:
                count = scan(self.database, label, root, report_progress, replace)
            except (OSError, ValueError, sqlite3.Error) as error:
                self.events.put(("error", str(error)))
            else:
                self.events.put(("complete", count))

        threading.Thread(target=run, daemon=True).start()
        self.window.after(100, self.poll, label)

    def poll(self, label):
        with self.progress_lock:
            latest = self.latest_progress
            self.latest_progress = None
        if latest is not None:
            count, relative, total = latest
            if total is not None:
                self.scan_progress.stop()
                percent = min(99, int(100 * count / total)) if total else 0
                self.scan_progress.configure(mode="determinate", value=percent)
                self.status.set(f"Scanning {label}… {percent}% • {count:,} / {total:,} files processed\nCurrent file: {relative or 'Starting scan…'}")
        while not self.events.empty():
            event, value = self.events.get_nowait()
            self.busy = False
            self.scan_progress.stop()
            self.scan_progress.pack_forget()
            self.add.configure(state="normal")
            self.update_dependency_button()
            if event == "complete":
                self.load_drives(label)
                self.refresh()
                self.status.set(f"100% — Scanned {value:,} files on {label}. Select All drives to search the entire catalog.")
            else:
                self.refresh()
                self.status.set(f"Scan stopped on {label}. The previous catalog was preserved.")
                messagebox.showerror("Scan stopped", f"{value}\n\nThe previous catalog was preserved.",
                                     parent=self.window)
            return
        self.window.after(100, self.poll, label)

    def close(self):
        if self.organizing:
            messagebox.showinfo("Organization in progress", "Wait for the file moves to finish before quitting.", parent=self.window)
            return
        if self.busy and not messagebox.askyesno(
            "Scan in progress", "Quit and discard the unfinished scan?", parent=self.window
        ):
            return
        self.window.destroy()


if __name__ == "__main__":
    data = Path.home() / ".drive-catalog" / "catalog.sqlite3"
    window = tk.Tk()
    try:
        initialize(data)
        Catalog(window, data)
    except (OSError, sqlite3.Error) as error:
        messagebox.showerror("Could not open Drive Catalog", str(error), parent=window)
        window.destroy()
    else:
        window.mainloop()
