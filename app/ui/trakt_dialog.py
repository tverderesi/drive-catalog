"""Explicit, read-only Trakt history view; independent of local catalog data."""
import tkinter as tk
from tkinter import ttk

from app.application.jobs import BackgroundJob
from app.infrastructure.trakt import TraktError, read_watched
from app.infrastructure.connection_credentials import CredentialStoreError


def open_trakt(parent, fetch=read_watched, saved_credentials=None):
    panel = tk.Toplevel(parent)
    panel.title("Trakt watched history")
    panel.transient(parent)
    panel.geometry("660x530")
    panel.minsize(510, 390)
    content = ttk.Frame(panel, padding=16, style="Inspector.TFrame")
    content.pack(fill="both", expand=True)

    ttk.Label(content, text="Trakt watched history", style="Inspector.Title.TLabel").pack(anchor="w")
    ttk.Label(content, text="Read your watched movies and episodes. Nothing is uploaded, merged into your catalog, or saved.",
              style="Inspector.Hint.TLabel", wraplength=480).pack(anchor="w", pady=(3, 10))

    form = ttk.Frame(content, style="Inspector.TFrame")
    form.pack(fill="x")
    client = tk.StringVar(master=panel)
    token = tk.StringVar(master=panel)
    for index, (text, variable, secret) in enumerate((("Trakt client ID", client, False),
                                                      ("OAuth access token", token, True))):
        ttk.Label(form, text=text, style="Inspector.TLabel").grid(row=index, column=0, sticky="w", padx=(0, 12))
        box = ttk.Entry(form, textvariable=variable, show="*" if secret else "")
        box.grid(row=index, column=1, sticky="ew", pady=2)
    form.columnconfigure(1, weight=1)
    status = tk.StringVar(master=panel, value="Enter credentials here for this read, or use saved credentials from Preferences → Connections.")
    table = ttk.Treeview(content, columns=("watched",), show="tree headings", style="Library.Treeview")
    table.heading("#0", text="Title")
    table.heading("watched", text="Watched")
    table.column("#0", width=280)
    table.column("watched", width=210)
    table.pack(fill="both", expand=True, pady=9)
    controls = ttk.Frame(content, style="Inspector.TFrame")
    controls.pack(fill="x")
    ttk.Label(content, textvariable=status, style="Inspector.Hint.TLabel", wraplength=460).pack(anchor="w", pady=5)
    pending = False
    unread_groups = {}

    def poll(job):
        nonlocal pending
        _, result = job.poll()
        if result is None:
            panel.after(100, lambda: poll(job))
            return
        pending = False
        read_button.state(["!disabled"])
        kind, snapshot = result
        if kind != "complete":
            status.set(str(snapshot) if isinstance(snapshot, TraktError) else "Trakt history could not be read.")
            return
        movie_count = len(snapshot.movies)
        episode_count = sum(len(show.episodes) for show in snapshot.shows)
        for movie in sorted(snapshot.movies, key=lambda movie: movie.title.casefold()):
            table.insert("", "end", text=movie.title, values=(f"Movie{f' / {movie.year}' if movie.year else ''}",))
        for show in sorted(snapshot.shows, key=lambda show: show.title.casefold()):
            group = table.insert("", "end", text=show.title, values=(f"{len(show.episodes)} watched episodes",))
            if show.episodes:
                placeholder = table.insert(group, "end", text="Episodes")
                unread_groups[group] = (placeholder, show.episodes)
        status.set(f"{movie_count:,} movies and {episode_count:,} episodes read. No local data changed.")

    def show_episodes(_):
        group = table.focus()
        pending_group = unread_groups.pop(group, None)
        if pending_group is not None:
            placeholder, episodes = pending_group
            table.delete(placeholder)
            for episode in episodes:
                table.insert(group, "end", text=f"S{episode.season:02d}E{episode.episode:02d}", values=("Episode",))

    table.bind("<<TreeviewOpen>>", show_episodes)

    def read():
        nonlocal pending
        if pending:
            return
        key, bearer = client.get().strip(), token.get().strip()
        if not key and not bearer and saved_credentials is not None:
            try:
                stored = saved_credentials()
            except CredentialStoreError as error:
                status.set(str(error))
                return
            if stored:
                key, bearer = stored
        if not key or not bearer:
            status.set("Connect in Preferences → Connections, or enter a client ID and access token.")
            return
        client.set("")
        token.set("")
        table.delete(*table.get_children())
        unread_groups.clear()
        read_button.state(["disabled"])
        status.set("Reading watched history from Trakt...")
        pending = True
        job = BackgroundJob(lambda _: fetch(key, bearer))
        panel.after(100, lambda: poll(job))

    def close():
        if pending:
            status.set("Wait for the current Trakt read to finish before closing.")
            return
        panel.destroy()

    read_button = ttk.Button(controls, text="Read from Trakt", command=read, style="Primary.TButton")
    read_button.pack(side="left")
    ttk.Button(controls, text="Close", command=close).pack(side="right")
    panel.protocol("WM_DELETE_WINDOW", close)
    panel.bind("<Escape>", lambda _: close())
    return panel
