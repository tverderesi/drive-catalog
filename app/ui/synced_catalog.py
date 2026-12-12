"""Read-only browser for snapshots in a local or cloud-synced folder."""
from pathlib import Path, PurePosixPath
import sqlite3
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from app.application.jobs import BackgroundJob
from app.domain.manual_media import show_identity
from app.infrastructure.catalog_sync import SnapshotError, catalog_revision, publish_snapshot, read_shared_folder
from app.ui.cover_grid import render_cover

ALL_DEVICES = "All devices"
VIEW_LIMIT = 1000
REFRESH_MS = 8000


def open_synced_catalog(parent, database, folder_hint=None):
    window = tk.Toplevel(parent)
    window.title("Library Sync")
    window.geometry("910x610")
    window.minsize(705, 460)
    window.transient(parent)
    frame = ttk.Frame(window, padding=15, style="Inspector.TFrame")
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Library Sync", style="Inspector.Title.TLabel").pack(anchor="w")
    ttk.Label(frame,
              text="Publish this device's catalog to a shared folder. Other devices can browse it without mounting your drives.",
              wraplength=680, style="Inspector.Hint.TLabel").pack(anchor="w", pady=(3, 11))
    toolbar = ttk.Frame(frame, style="Inspector.TFrame")
    toolbar.pack(fill="x", pady=(0, 7))
    folder = tk.StringVar(master=window, value=str(folder_hint or ""))
    folder_label = ttk.Label(toolbar, textvariable=folder, style="Inspector.Hint.TLabel", wraplength=360)
    folder_label.pack(side="left", padx=(0, 8))
    choose_button = ttk.Button(toolbar, text="Choose sync folder")
    choose_button.pack(side="left")
    refresh_button = ttk.Button(toolbar, text="Refresh")
    refresh_button.pack(side="left", padx=6)
    publish_button = ttk.Button(toolbar, text="Publish this device")
    publish_button.pack(side="right")

    publish_options = ttk.Frame(frame, style="Inspector.TFrame")
    publish_options.pack(fill="x", pady=(0, 9))
    device = tk.StringVar(master=window, value={"darwin": "Mac", "win32": "Windows PC"}.get(sys.platform, "Computer"))
    artwork = tk.BooleanVar(master=window, value=True)
    auto_publish = tk.BooleanVar(master=window, value=False)
    ttk.Label(publish_options, text="This device:", style="Inspector.TLabel").pack(side="left")
    ttk.Entry(publish_options, textvariable=device, width=19).pack(side="left", padx=5)
    ttk.Checkbutton(publish_options, text="Include cached artwork", variable=artwork).pack(side="left", padx=8)
    auto_control = ttk.Checkbutton(publish_options, text="Keep publishing changes while open", variable=auto_publish,
                                   state="disabled")
    auto_control.pack(side="left", padx=5)

    filters = ttk.Frame(frame, style="Inspector.TFrame")
    filters.pack(fill="x", pady=(2, 8))
    source = tk.StringVar(master=window, value=ALL_DEVICES)
    picker = ttk.Combobox(filters, textvariable=source, values=(ALL_DEVICES,), width=25, state="readonly")
    picker.pack(side="left")
    query = tk.StringVar(master=window)
    ttk.Label(filters, text="Search synced files", style="Inspector.TLabel").pack(side="left", padx=(12, 5))
    ttk.Entry(filters, textvariable=query).pack(side="left", fill="x", expand=True)

    footer = ttk.Label(frame, style="Inspector.Hint.TLabel", wraplength=680)
    footer.pack(side="bottom", fill="x", pady=(5, 0))
    viewer = ttk.Panedwindow(frame, orient="horizontal")
    viewer.pack(fill="both", expand=True)
    left = ttk.Frame(viewer)
    viewer.add(left, weight=4)
    table = ttk.Treeview(left, columns=("title", "drive", "device"), show="headings", style="Library.Treeview", selectmode="browse")
    for key, label, width in (("title", "File", 265), ("drive", "Drive", 105), ("device", "Published by", 124)):
        table.heading(key, text=label)
        table.column(key, width=width, stretch=key == "title")
    scrollbar = ttk.Scrollbar(left, command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(fill="both", expand=True)
    panel = ttk.Frame(viewer, width=217, style="Inspector.TFrame", padding=8)
    panel.pack_propagate(False)
    viewer.add(panel, weight=0)
    cover = ttk.Label(panel, style="Inspector.TLabel")
    cover.pack(anchor="center")
    details = ttk.Label(panel, text="Select a synced file", style="Inspector.TLabel", wraplength=197, justify="left")
    details.pack(anchor="w", pady=6)

    peers = {}
    visible = {}
    current_job = None
    auto_id = None
    poll_id = None
    search_id = None
    last_pending = 0
    published_settings = None
    published_revision = None

    def render():
        nonlocal search_id
        if search_id is not None:
            window.after_cancel(search_id)
            search_id = None
        previously_selected = table.selection()
        previous_key = visible.get(previously_selected[0], (None, None)) if previously_selected else (None, None)
        table.delete(*table.get_children())
        visible.clear()
        name = source.get()
        needle = query.get().strip().casefold()
        total = 0
        target = None
        for _, snapshot in peers.values():
            display = f"{snapshot.device}  [{snapshot.source[:6]}]"
            if name not in (ALL_DEVICES, display):
                continue
            for entry in snapshot.entries:
                title = entry.tags.get("Title") or PurePosixPath(entry.relative_path).name
                if needle and not any(needle in value.casefold() for value in
                                      (title, entry.relative_path, entry.drive, entry.tags.get("Show", ""))):
                    continue
                total += 1
                if total <= VIEW_LIMIT:
                    row = table.insert("", "end", values=(title, entry.drive, display))
                    visible[row] = (snapshot, entry)
                    if previous_key[0] is not None and (snapshot.source, entry.drive, entry.relative_path) == (
                        previous_key[0].source, previous_key[1].drive, previous_key[1].relative_path
                    ):
                        target = row
        if target:
            table.selection_set(target)
            table.see(target)
        show_details()
        summary = f"{total:,} matching files across {len(peers)} snapshot(s)." if folder.get() else "Choose the same shared folder on both devices."
        if total > VIEW_LIMIT:
            summary += f" Showing the first {VIEW_LIMIT:,}; search to narrow the list."
        if last_pending:
            summary += f" Waiting for {last_pending} incomplete or unavailable snapshot(s)."
        footer.configure(text=summary)

    def show_details(_=None):
        cover.image = None
        cover.configure(image="")
        selection = table.selection()
        if not selection or selection[0] not in visible:
            details.configure(text="Select a synced file")
            return
        snapshot, entry = visible[selection[0]]
        try:
            known_show = show_identity(entry.tags.get("Show", ""))
        except ValueError:
            known_show = ""
        group = next((show for show in snapshot.shows if show.key == known_show), None)
        art = entry.artwork or (group.artwork if group else None)
        if art:
            cover.image = render_cover(window, art, poster=entry.category in {"Movies & videos", "TV shows"})
            if cover.image:
                cover.configure(image=cover.image)
        content = [f"{entry.drive} / {entry.relative_path}", entry.category, entry.resolution,
                   f"{entry.size:,} bytes", f"Published {snapshot.updated}", ""]
        if group:
            if group.title:
                content.append(f"Collection: {group.title}")
            if group.genre:
                content.append(f"Show genre: {group.genre}")
            if group.overview:
                content.extend(("", group.overview))
        for tag, value in entry.tags.items():
            if value:
                content.append(f"{tag}: {value}")
        details.configure(text="\n".join(content))

    def delayed_search(*_):
        nonlocal search_id
        if search_id is not None:
            window.after_cancel(search_id)
        search_id = window.after(150, render)

    def work(task, finish, label, on_error=None):
        nonlocal current_job, poll_id
        if current_job is not None:
            return
        for button in (choose_button, refresh_button, publish_button):
            button.state(["disabled"])
        if label:
            footer.configure(text=label)
        current_job = BackgroundJob(lambda _: task())
        def poll():
            nonlocal current_job, poll_id
            poll_id = None
            _, result = current_job.poll()
            if result is None:
                poll_id = window.after(80, poll)
                return
            current_job = None
            for button in (choose_button, refresh_button, publish_button):
                button.state(["!disabled"])
            kind, payload = result
            if kind == "complete":
                finish(payload)
            else:
                if on_error is not None:
                    on_error()
                footer.configure(text=str(payload) if isinstance(payload, SnapshotError) else "Couldn't access the sync folder or catalog.")
        poll_id = window.after(80, poll)

    def refresh(silent=False):
        if not folder.get():
            return
        path = Path(folder.get())
        def finish(result):
            nonlocal peers, last_pending
            updated, pending = result
            if pending == last_pending and {n: s[0] for n, s in updated.items()} == {n: s[0] for n, s in peers.items()} and silent:
                return
            peers, last_pending = updated, pending
            names = (ALL_DEVICES, *(f"{data.device}  [{data.source[:6]}]" for _, data in peers.values()))
            picker.configure(values=names)
            if source.get() not in names:
                source.set(ALL_DEVICES)
            render()
        work(lambda: read_shared_folder(path, peers), finish, None if silent else "Reading the shared folder...")

    def choose():
        nonlocal peers, last_pending
        selected = filedialog.askdirectory(parent=window, title="Choose a local or cloud-synced folder", mustexist=True)
        if selected:
            folder.set(selected)
            peers = {}
            last_pending = 0
            source.set(ALL_DEVICES)
            render()
            refresh()

    def settings():
        return Path(folder.get()), device.get(), artwork.get()

    def settings_changed(*_):
        if published_settings != settings():
            auto_publish.set(False)
            auto_control.state(["disabled"])

    def publish(automatic=False):
        nonlocal published_settings, published_revision
        if not folder.get():
            choose()
            return
        if not automatic and not messagebox.askokcancel("Publish this catalog?",
             "This shares drive labels, relative filenames and catalog tags"
             + (", including cached cover art" if artwork.get() else "")
             + ". It does not share media files, mount paths, or private notes.\n\n"
             + folder.get(), parent=window):
            return
        chosen = settings()
        path, label, include_art = chosen
        def snapshot():
            before = catalog_revision(database)
            _, count = publish_snapshot(database, path, label, artwork=include_art)
            return count, before
        def finish(result):
            nonlocal published_settings, published_revision
            count, published_revision = result
            published_settings = chosen
            if settings() == published_settings:
                auto_control.state(["!disabled"])
            footer.configure(text=f"Published {count:,} catalog entries.")
            refresh(silent=True)
        work(snapshot, finish, "Publishing the catalog...", on_error=lambda: auto_publish.set(False))

    def tick():
        nonlocal auto_id
        try:
            different = auto_publish.get() and published_settings == settings() and catalog_revision(database) != published_revision
        except OSError:
            auto_publish.set(False)
            different = False
        if different:
            publish(automatic=True)
        else:
            refresh(silent=True)
        auto_id = window.after(REFRESH_MS, tick)

    def close():
        if current_job is not None:
            footer.configure(text="Wait for the current snapshot operation to finish before closing.")
            return "break"
        window.destroy()
        return "break"

    def cleanup(event):
        if event.widget is window:
            for callback in (auto_id, poll_id, search_id):
                if callback is not None:
                    window.after_cancel(callback)

    choose_button.configure(command=choose)
    refresh_button.configure(command=refresh)
    publish_button.configure(command=publish)
    picker.bind("<<ComboboxSelected>>", lambda _: render())
    table.bind("<<TreeviewSelect>>", show_details)
    query.trace_add("write", delayed_search)
    for variable in (folder, device, artwork):
        variable.trace_add("write", settings_changed)
    window.bind("<Escape>", lambda _: close())
    window.bind("<Destroy>", cleanup, add="+")
    window.protocol("WM_DELETE_WINDOW", close)
    render()
    auto_id = window.after(REFRESH_MS, tick)
    return window
