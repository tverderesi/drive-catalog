"""Offline external-drive inventory and duplicate review."""
import json
import os
import queue
import re
import shutil
import sqlite3
import stat
import threading
import unicodedata
from contextlib import closing
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from media_metadata import inspect_media, thumbnail

VIDEO = {".mkv", ".mp4", ".avi", ".mov", ".m4v", ".wmv", ".webm", ".mpg", ".mpeg", ".ts"}
AUDIO = {".mp3", ".flac", ".wav", ".aac", ".m4a", ".aiff", ".aif", ".ogg", ".opus", ".wma", ".alac"}
PICTURE = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".avif",
           ".bmp", ".tiff", ".tif", ".dng", ".cr2", ".cr3", ".nef", ".arw", ".raf", ".svg"}
MEDIA = VIDEO | AUDIO | PICTURE
GAME = {".nes", ".sfc", ".smc", ".gb", ".gbc", ".gba", ".nds", ".3ds",
        ".n64", ".z64", ".v64", ".gcm", ".wbfs", ".xci", ".nsp"}
SOFTWARE = {".exe", ".msi", ".msix", ".appimage", ".deb", ".rpm",
            ".dmg", ".pkg", ".apk", ".appx"}
CATEGORIES = ("All types", "Movies & videos", "TV shows", "Music", "Pictures",
              "Games", "Software", "Disc images", "Other")
LABEL_PREFIXES = {"General": "HDD", "Movies & videos": "MOV", "TV shows": "TV",
                  "Music": "MU", "Pictures": "PIC", "Games": "GAME", "Software": "SW",
                  "Disc images": "DISC", "Mixed": "MIX"}
TV_FOLDERS = {"tv", "tv shows", "tv series", "television", "series"}
GAME_FOLDERS = {"games", "video games", "roms", "steamapps", "gog games"}
SOFTWARE_FOLDERS = {"software", "applications", "apps", "installers"}
QUALITY = {"8k": 4320, "4320p": 4320, "4k": 2160, "2160p": 2160,
           "1440p": 1440, "1080p": 1080, "1080i": 1080, "720p": 720,
           "576p": 576, "480p": 480}
RELEASE = re.compile(r"\b(?:" + "|".join(QUALITY) + r"|uhd|blu[ -]?ray|bdrip|remux|web[ -]?(?:dl|rip)|hdtv|x26[45]|hevc|av1)\b")
RESOLUTION = re.compile(r"\b(?:" + "|".join(QUALITY) + r")\b")
EDITION = re.compile(r"\b(?:extended|directors? cut|theatrical|unrated|uncut|criterion|remastered|final cut|special edition)\b")
EPISODE = re.compile(r"\b(?:s\d{1,2}\s*e\d{1,3}|\d{1,2}x\d{1,3})")
YEAR = re.compile(r"(?<= )(?:19\d{2}|20\d{2})(?=$| )")


def normalized(value):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold()))


def content_type(path, root="", fields=None):
    # Relative paths from both Windows and POSIX catalogs may appear here.
    parts = path.replace("\\", "/").split("/")
    folders = [normalized(part) for part in root.replace("\\", "/").split("/") if part]
    folders = folders[-1:] + [normalized(part) for part in parts[:-1]]
    name = Path(parts[-1])
    suffix = name.suffix.casefold()
    if suffix in VIDEO:
        tags = json.loads(fields) if fields else {}
        if tags.get("Show") or (tags.get("Season") and tags.get("Episode")):
            return "TV shows"
        if tags.get("Audio codec") and not tags.get("Video codec"):
            return "Music"
        is_episode = EPISODE.search(normalized(name.stem))
        is_tv_folder = any(folder in TV_FOLDERS or re.fullmatch(r"season \d+", folder)
                           for folder in folders)
        return "TV shows" if is_episode or is_tv_folder else "Movies & videos"
    if suffix in AUDIO:
        return "Music"
    if suffix in PICTURE:
        return "Pictures"
    if suffix in GAME:
        return "Games"
    for folder in reversed(folders):
        if folder in GAME_FOLDERS:
            return "Games"
        if folder in SOFTWARE_FOLDERS:
            return "Software"
    if suffix in SOFTWARE:
        return "Software"
    if suffix in {".iso", ".img", ".bin", ".cue", ".chd"}:
        return "Disc images"
    return "Other"


def identify(name):
    path = Path(name)
    if path.suffix.casefold() not in VIDEO:
        return "file:" + unicodedata.normalize("NFKC", name).casefold(), 0, "—"
    stem = normalized(path.stem)
    resolution = RESOLUTION.search(stem)
    release = RELEASE.search(stem)
    title = stem[:release.start()].strip() if release and release.start() else stem
    years = list(YEAR.finditer(title))
    if years and not EPISODE.search(title):
        year = years[-1]
        if year.end() == len(title) or EDITION.search(title[year.end():]):
            title = title[:year.end()]
    editions = sorted(set(EDITION.findall(stem)))
    kind = "episode:" if EPISODE.search(stem) else "video:"
    return kind + (title or stem) + "|" + ",".join(editions), (
        QUALITY[resolution[0]] if resolution else 0
    ), (resolution[0].upper() if resolution else "Unknown")


def open_db(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.create_function("fold", 1, str.casefold, deterministic=True)
    db.create_function("content_type", 3, content_type, deterministic=True)
    db.execute("PRAGMA foreign_keys = ON")
    return db


def next_label(category, used):
    prefix = LABEL_PREFIXES[category]
    used = {label.casefold() for label in used}
    number = 1
    while f"{prefix}-{number:03d}".casefold() in used:
        number += 1
    return f"{prefix}-{number:03d}"


def check_label(db, label, previous=None):
    if (not label or label.casefold() == "all drives" or db.execute(
        "SELECT 1 FROM drives WHERE fold(label) = ? AND label IS NOT ?",
        (label.casefold(), previous),
    ).fetchone()):
        raise ValueError("Enter a unique physical label.")


def rename_drive(database, previous, label):
    with closing(open_db(database)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        check_label(db, label, previous)
        db.execute("PRAGMA defer_foreign_keys = ON")
        updated = db.execute("UPDATE drives SET label=? WHERE label=?", (label, previous))
        if not updated.rowcount:
            raise ValueError("The drive is no longer in the catalog.")
        db.execute("UPDATE files SET drive=? WHERE drive=?", (label, previous))
        db.execute("UPDATE file_details SET drive=? WHERE drive=?", (label, previous))


def suggested_category(db, label):
    types = {row[0] for row in db.execute("""
        SELECT DISTINCT content_type(files.path, drives.root, file_details.fields)
        FROM files JOIN drives ON drives.label = files.drive
        LEFT JOIN file_details ON (file_details.drive, file_details.path) = (files.drive, files.path)
        WHERE files.drive = ?
    """, (label,))}
    types &= LABEL_PREFIXES.keys()
    if len(types) == 1:
        return types.pop()
    return "Mixed" if types else "General"


def scan(database, label, root, progress, replace=False):
    if not root.is_dir():
        raise OSError(f"Folder unavailable: {root}")
    batch = []
    details = []
    count = 0
    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    thumbnail.cache_clear()

    def flush(db):
        db.executemany("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?)", batch)
        db.executemany("INSERT INTO file_details VALUES (?, ?, ?, ?)", details)
        batch.clear()
        details.clear()

    def fail(error):
        raise error

    with closing(open_db(database)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if replace:
            changed = db.execute("UPDATE drives SET root=?, scanned=? WHERE label=?",
                                 (str(root), datetime.now().isoformat(timespec="seconds"), label))
            if not changed.rowcount:
                raise ValueError("The selected catalog entry no longer exists.")
            db.execute("DELETE FROM files WHERE drive=?", (label,))
        else:
            check_label(db, label)
            db.execute("INSERT INTO drives VALUES (?, ?, ?)",
                       (label, str(root), datetime.now().isoformat(timespec="seconds")))
        for directory, folders, files in os.walk(root, onerror=fail):
            base = Path(directory)
            folders[:] = [name for name in folders if not (base / name).is_symlink()
                           and not getattr(base / name, "is_junction", lambda: False)()]
            for name in files:
                path = base / name
                metadata = path.lstat()
                if not stat.S_ISREG(metadata.st_mode):
                    continue
                key, quality, resolution = identify(name)
                relative = str(path.relative_to(root))
                suffix = path.suffix.casefold()
                fields = {"Modified": datetime.fromtimestamp(metadata.st_mtime).isoformat(timespec="seconds")}
                artwork = b""
                if suffix in MEDIA:
                    media, height, artwork = inspect_media(
                        path, ffprobe, ffmpeg, picture=suffix in PICTURE, audio=suffix in AUDIO
                    )
                    fields.update(media)
                    if height:
                        quality = height
                        resolution = fields["Dimensions"]
                    if suffix in VIDEO:
                        if quality:
                            fields["Resolution source"] = "Video stream" if height else "Filename"
                batch.append((label, relative, metadata.st_size, key, quality, resolution))
                details.append((label, relative, json.dumps(fields, ensure_ascii=False), artwork or None))
                count += 1
                if len(batch) == 1000:
                    flush(db)
                    progress(count)
        flush(db)
    return count


def initialize(database):
    database.parent.mkdir(parents=True, exist_ok=True)
    with closing(open_db(database)) as db:
        db.executescript("""
            PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS drives (
                label TEXT PRIMARY KEY, root TEXT NOT NULL, scanned TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS files (
                drive TEXT REFERENCES drives(label), path TEXT, size INTEGER,
                match_key TEXT, quality INTEGER, resolution TEXT,
                PRIMARY KEY (drive, path)
            );
            CREATE INDEX IF NOT EXISTS files_match ON files(match_key);
            CREATE TABLE IF NOT EXISTS file_details (
                drive TEXT NOT NULL, path TEXT NOT NULL, fields TEXT NOT NULL,
                artwork BLOB, PRIMARY KEY (drive, path),
                FOREIGN KEY (drive, path) REFERENCES files(drive, path) ON DELETE CASCADE
            );
        """)


def display_size(size):
    amount = float(size)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if amount < 1024 or unit == "PiB":
            return f"{size} B" if unit == "B" else f"{amount:,.1f} {unit}"
        amount /= 1024


class DriveLabelDialog(simpledialog.Dialog):
    def __init__(self, parent, used, category, previous=None):
        self.used = used
        self.category = category
        self.previous = previous
        super().__init__(parent, "Physical drive label")

    def body(self, frame):
        ttk.Label(frame, text="Print this label and stick it on the drive.").pack(anchor="w")
        ttk.Label(frame, text="Content for suggested label").pack(anchor="w", pady=(10, 3))
        self.contents = ttk.Combobox(frame, values=tuple(LABEL_PREFIXES), state="readonly")
        self.contents.set(self.category)
        self.contents.pack(fill="x")
        self.contents.bind("<<ComboboxSelected>>", self.suggest)
        ttk.Label(frame, text="Physical label").pack(anchor="w", pady=(10, 3))
        self.entry = ttk.Entry(frame, width=36)
        self.entry.pack(fill="x")
        ttk.Button(frame, text="Use suggested label", command=self.suggest).pack(anchor="w", pady=(6, 0))
        if self.previous:
            self.entry.insert(0, self.previous)
        else:
            self.suggest()
        return self.entry

    def suggest(self, _event=None):
        self.entry.delete(0, "end")
        self.entry.insert(0, next_label(self.contents.get(), self.used))

    def validate(self):
        label = self.entry.get().strip()
        used = {value.casefold() for value in self.used if value != self.previous}
        if not label or label.casefold() in used:
            messagebox.showerror("Physical label", "Enter a unique physical label.", parent=self)
            return False
        self.result = label
        return True


class Catalog:
    def __init__(self, window, database):
        self.window = window
        self.database = database
        self.events = queue.Queue()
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
        self.tabs = ttk.Notebook(main)
        self.tabs.pack(fill="both", expand=True, pady=(14, 8))
        self.catalog = self.table("Inventory", [
            ("Drive label", 120), ("Path on drive", 530), ("File type", 125),
            ("Resolution", 90), ("Size", 85)])
        self.matches = self.table("Duplicate review", [
            ("Likely match", 290), ("Drive label", 110), ("Path on drive", 320),
            ("Resolution", 85), ("Size", 85), ("Review", 150)])
        self.registry = self.table("Drives", [
            ("Physical label", 145), ("Last scanned folder", 450), ("Last scan", 170),
            ("Files", 85), ("Cataloged size", 115)], files=False)
        actions = ttk.Frame(self.registry.master)
        actions.grid(row=2, column=0, sticky="w", pady=6)
        ttk.Button(actions, text="Change label…", command=self.change_label).pack(side="left")
        ttk.Button(actions, text="Copy label", command=self.copy_label).pack(side="left", padx=6)
        ttk.Button(actions, text="View files", command=self.view_drive).pack(side="left")
        self.registry.bind("<Double-1>", lambda _: self.view_drive())
        self.tabs.bind("<<NotebookTabChanged>>", lambda _: self.refresh())
        self.status = tk.StringVar()
        ttk.Label(main, textvariable=self.status, wraplength=1040).pack(anchor="w")
        self.load_drives()
        self.refresh()

    def table(self, title, columns, files=True):
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text=title)
        table = ttk.Treeview(frame, columns=tuple(label for label, _ in columns), show="headings")
        table.entries = {}
        for label, width in columns:
            table.heading(label, text=label)
            table.column(label, width=width, stretch=label in {"Path on drive", "Last scanned folder"})
        vertical = ttk.Scrollbar(frame, command=table.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=table.xview)
        table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        if files:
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
        information = (f"Drive label: {label}\nLast scanned: {drive['scanned']}\n"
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
        tab = self.tabs.index("current")
        if tab == 2:
            self.refresh_registry()
            return
        reviewing = tab == 1
        table = self.matches if reviewing else self.catalog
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
                rows = db.execute(f"""
                    SELECT files.*, root, fields {source} WHERE {match}
                    ORDER BY files.drive, files.path LIMIT 2001
                """, params).fetchall()
        for row in rows[:2000]:
            entry = (row["drive"], row["path"], content_type(row["path"], row["root"], row["fields"]),
                     row["resolution"], display_size(row["size"]))
            values = entry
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
            else:
                status = "Double-click a file to see its saved location. Drive catalogs stay available offline."
            if len(rows) > 2000:
                status = "Showing the first 2,000 rows. Narrow the search for more. " + status
            self.status.set(status)

    def refresh_registry(self):
        table = self.registry
        selected = table.selection()
        table.delete(*table.get_children())
        with closing(open_db(self.database)) as db:
            rows = db.execute("""
                SELECT label, root, scanned, COUNT(files.path), COALESCE(SUM(files.size), 0)
                FROM drives LEFT JOIN files ON files.drive = drives.label
                GROUP BY label ORDER BY label COLLATE NOCASE
            """).fetchall()
        for label, root, scanned, count, size in rows:
            table.insert("", "end", iid=label, values=(label, root, scanned, f"{count:,}", display_size(size)))
        if selected and table.exists(selected[0]):
            table.selection_set(selected[0])
        if not self.busy:
            self.status.set("Match the physical label to your drive, then select View files to browse it.")

    def copy_label(self):
        selected = self.registry.selection()
        if selected:
            self.window.clipboard_clear()
            self.window.clipboard_append(selected[0])

    def view_drive(self):
        selected = self.registry.selection()
        if selected:
            self.drive.set(selected[0])
            self.search.set("")
            self.category.current(0)
            self.tabs.select(0)

    def change_label(self):
        selected = self.registry.selection()
        if not selected or self.busy:
            return
        previous = selected[0]
        with closing(open_db(self.database)) as db:
            category = suggested_category(db, previous)
        dialog = DriveLabelDialog(self.window, self.drives["values"], category, previous)
        if dialog.result and dialog.result != previous:
            try:
                rename_drive(self.database, previous, dialog.result)
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror("Could not change label", str(error), parent=self.window)
                return
            self.load_drives(dialog.result)
            self.refresh()
            self.registry.selection_set(dialog.result)

    def add_drive(self):
        dialog = DriveLabelDialog(self.window, self.drives["values"], "General")
        if dialog.result:
            self.choose_folder(dialog.result)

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
        self.status.set(f"Scanning {label}…")

        def run():
            try:
                count = scan(self.database, label, root, lambda n: self.events.put(("progress", n)), replace)
            except (OSError, ValueError, sqlite3.Error) as error:
                self.events.put(("error", str(error)))
            else:
                self.events.put(("complete", count))

        threading.Thread(target=run, daemon=True).start()
        self.window.after(100, self.poll, label)

    def poll(self, label):
        while not self.events.empty():
            event, value = self.events.get_nowait()
            if event == "progress":
                self.status.set(f"Scanning {label}… {value:,} files")
                continue
            self.busy = False
            self.add.configure(state="normal")
            if event == "complete":
                self.load_drives(label)
                self.refresh()
                self.status.set(f"Scanned {value:,} files on {label}. Select All drives to search the entire catalog.")
            else:
                self.refresh()
                messagebox.showerror("Scan stopped", f"{value}\n\nThe previous catalog was preserved.",
                                     parent=self.window)
            return
        self.window.after(100, self.poll, label)

    def close(self):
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
