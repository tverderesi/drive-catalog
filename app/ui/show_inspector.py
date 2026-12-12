"""Keep the selected show's episodes beside the poster gallery."""
import tkinter as tk
from tkinter import ttk
from app.domain.cover_library import episode_order

ALL = "All seasons"


def season_label(cover):
    season = episode_order(cover)[0]
    return f"Season {season[1]}" if season[0] == 0 else "Unknown season"


class ShowInspector(ttk.Frame):
    def __init__(self, parent, icon, on_open, on_menu, on_bulk, on_back):
        super().__init__(parent, style="Inspector.TFrame", padding=(12, 8))
        self.group = None
        self.visible_rows = {}
        self.on_open = on_open
        self.on_menu = on_menu
        self.on_bulk = on_bulk
        self.on_back = on_back
        ttk.Label(self, text="SHOW DETAILS", style="Inspector.Caption.TLabel").pack(anchor="w", pady=(0, 9))
        hero = ttk.Frame(self, style="Show.TFrame", padding=(11, 9))
        hero.pack(fill="x")
        self.title = ttk.Label(hero, style="Show.Title.TLabel", image=icon, compound="left", wraplength=240)
        self.title.pack(anchor="w")
        self.subtitle = ttk.Label(hero, style="Show.Hint.TLabel")
        self.subtitle.pack(anchor="w", pady=(4, 0))

        controls = ttk.Frame(self, style="Inspector.TFrame")
        controls.pack(fill="x", pady=(12, 6))
        ttk.Label(controls, text="Episodes", style="Inspector.Title.TLabel").pack(side="left")
        self.season = tk.StringVar(value=ALL)
        self.season_filter = ttk.Combobox(controls, textvariable=self.season, state="readonly", width=12)
        self.season_filter.pack(side="right")
        self.season_filter.bind("<<ComboboxSelected>>", lambda _: self.show_season())
        self.season_filter.bind("<Escape>", lambda _: self.on_back())

        footer = ttk.Frame(self, style="Inspector.TFrame")
        footer.pack(fill="x", side="bottom", pady=(6, 0))
        self.bulk = ttk.Button(footer, text="Edit selected metadata", command=self.on_bulk, state="disabled")
        self.bulk.pack(side="left", fill="x", expand=True)
        self.actions = ttk.Button(footer, text="Actions", width=7, command=self.open_actions, state="disabled")
        self.actions.pack(side="right", padx=(5, 0))
        self.hint = ttk.Label(self, text="Right-click or Shift+F10 for file actions.",
                              style="Inspector.Hint.TLabel", wraplength=240)
        self.hint.pack(side="bottom", anchor="w", pady=(5, 0))

        rows = ttk.Frame(self, style="Inspector.TFrame")
        rows.pack(fill="both", expand=True)
        self.table = ttk.Treeview(rows, columns=("episode", "title", "drive"), show="headings",
                                  selectmode="extended", height=6, style="Library.Treeview")
        for name, label, width in (("episode", "Ep.", 43), ("title", "Episode", 139), ("drive", "Drive", 73)):
            self.table.heading(name, text=label)
            self.table.column(name, width=width, minwidth=30, stretch=name == "title")
        self.table.tag_configure("stripe", background="#eef4fc")
        bar = ttk.Scrollbar(rows, command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", lambda _: self.update_selection())
        self.table.bind("<Escape>", lambda _: self.on_back())
        self.table.bind("<Return>", self.open_current)
        self.table.bind("<Double-1>", self.open_at)
        self.table.bind("<Button-3>", self.popup_at)
        self.table.bind("<Shift-F10>", lambda _: self.on_menu(self.table.winfo_rootx() + 12,
                                                               self.table.winfo_rooty() + 25))
        if self.tk.call("tk", "windowingsystem") == "aqua":
            for sequence in ("<Button-2>", "<Control-Button-1>"):
                self.table.bind(sequence, self.popup_at)

    def set_show(self, group, busy):
        self.busy = busy
        if self.group == group:
            self.update_selection()
            return
        old_key = self.group.key if self.group else None
        self.group = group
        count = group.episode_count
        drives = len(group.drives)
        self.title.configure(text=f"  {group.title}")
        self.subtitle.configure(text=f"{count} {'episode' if count == 1 else 'episodes'}  /  "
                                     f"{drives} {'drive' if drives == 1 else 'drives'}")
        seasons = tuple(dict.fromkeys(season_label(cover) for cover in group.episodes))
        self.season_filter.configure(values=(ALL, *seasons))
        if group.key != old_key or self.season.get() not in (ALL, *seasons):
            self.season.set(ALL)
        self.show_season()

    def show_season(self):
        self.table.delete(*self.table.get_children())
        self.visible_rows.clear()
        season = self.season.get()
        for position, cover in enumerate(self.group.episodes):
            if season != ALL and season_label(cover) != season:
                continue
            season_key, episode_key, *_ = episode_order(cover)
            number = f"{episode_key[1]:02d}" if episode_key[0] == 0 else "-"
            if season == ALL and season_key[0] == 0 and episode_key[0] == 0:
                number = f"S{season_key[1]}E{number}"
            item = self.table.insert("", "end", values=(number, cover.title, cover.drive),
                                     tags=("stripe",) if position % 2 else ())
            self.visible_rows[item] = cover.item
        self.update_selection()

    def selection(self):
        return [self.visible_rows[item] for item in self.table.selection() if item in self.visible_rows]

    def update_selection(self):
        amount = len(self.selection())
        self.actions.configure(state="normal" if amount else "disabled")
        self.bulk.configure(text=f"Edit metadata for {amount} files" if amount > 1 else "Edit selected metadata",
                            state="normal" if amount > 1 and not self.busy else "disabled")

    def open_actions(self):
        return self.on_menu(self.actions.winfo_rootx(), self.actions.winfo_rooty() + self.actions.winfo_height())

    def focus_episodes(self):
        self.table.focus_set()
        if self.table.get_children() and not self.table.selection():
            first = self.table.get_children()[0]
            self.table.focus(first)
            self.table.selection_set(first)

    def open_current(self, _):
        if len(self.selection()) == 1:
            self.on_open()
        return "break"

    def open_at(self, event):
        item = self.table.identify_row(event.y)
        if item:
            self.table.selection_set(item)
            self.on_open()
        return "break"

    def popup_at(self, event):
        item = self.table.identify_row(event.y)
        if item:
            if item not in self.table.selection():
                self.table.selection_set(item)
            self.table.focus(item)
            self.on_menu(event.x_root, event.y_root)
        return "break"
