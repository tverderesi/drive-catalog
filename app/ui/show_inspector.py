"""Keep the selected show's episodes beside the poster gallery."""
import tkinter as tk
from tkinter import ttk
from app.domain.cover_library import episode_order
from app.ui.episode_style import EpisodeArtwork
from app.ui.library_style import PANEL, round_frame

ALL = "All seasons"


def season_label(cover):
    season = episode_order(cover)[0]
    return f"Season {season[1]}" if season[0] == 0 else "Unknown season"


class ShowInspector(ttk.Frame):
    def __init__(self, parent, icon, on_open, on_menu, on_bulk, on_back, on_select, on_fetch=None):
        style = ttk.Style(parent)
        round_frame(style, "InlineEpisodes", PANEL, None)
        super().__init__(parent, style="InlineEpisodes.TFrame", padding=(14, 12))
        self.on_select = on_select
        self.on_fetch = on_fetch
        style.layout("Episode.Treeview", [("Treeview.padding", {"sticky": "nsew",
                     "children": [("Treeview.treearea", {"sticky": "nsew"})]})])
        style.map("Episode.Treeview", bordercolor=[("focus", PANEL)], focuscolor=[("focus", PANEL)])
        self.group = None
        self.details = None
        self.visible_rows = {}
        self.visible_covers = {}
        self.wide_specs = False
        self.episode_art = EpisodeArtwork(self)
        self.row_badges = {}
        self.on_open = on_open
        self.on_menu = on_menu
        self.on_bulk = on_bulk
        self.on_back = on_back
        hero = ttk.Frame(self, style="Inspector.TFrame")
        hero.pack(fill="x")
        self.title = ttk.Label(hero, style="Inspector.Title.TLabel", image=icon, compound="left")
        self.title.pack(side="left")
        ttk.Button(hero, text="Close episodes", style="Inspector.Tool.TButton", command=self.on_back).pack(side="right")
        self.subtitle = ttk.Label(self, style="Inspector.Hint.TLabel")
        self.subtitle.pack(anchor="w", pady=(4, 0), padx=(24, 0))

        controls = ttk.Frame(self, style="Inspector.TFrame")
        controls.pack(fill="x", pady=(9, 7))
        ttk.Label(controls, text="Episodes", style="Inspector.Title.TLabel").pack(side="left")
        self.season = tk.StringVar(value=ALL)
        self.season_filter = ttk.Combobox(controls, textvariable=self.season, state="readonly", width=9, style="Inspector.Season.TCombobox")
        self.season_filter.pack(side="right")
        self.fetch = None
        if self.on_fetch is not None:
            self.fetch = ttk.Button(controls, text="Fetch metadata", command=self.on_fetch,
                                    style="Inspector.Tool.TButton")
            self.fetch.pack(side="right", padx=(0, 6))
        self.season_filter.bind("<<ComboboxSelected>>", lambda _: self.show_season())
        self.season_filter.bind("<Escape>", lambda _: self.on_back())

        footer = ttk.Frame(self, style="Inspector.TFrame")
        footer.pack(fill="x", side="bottom", pady=(6, 0))
        self.bulk = ttk.Button(footer, text="Edit selected metadata", command=self.on_bulk, state="disabled", style="Inspector.Tool.TButton")
        self.bulk.pack(side="left")
        self.actions = ttk.Button(footer, text="Actions", width=7, command=self.open_actions, state="disabled", style="Inspector.Tool.TButton")
        self.actions.pack(side="right", padx=(5, 0))
        self.hint = ttk.Label(self, text="Select an episode for details. Right-click for file actions.",
                              style="Inspector.Hint.TLabel", wraplength=240)
        self.hint.pack_forget()

        rows = ttk.Frame(self, style="Inspector.TFrame")
        rows.pack(fill="x")
        self.table = ttk.Treeview(rows, columns=("episode", "title", "technical", "action"),
                                  displaycolumns=("episode", "title", "action"), show="",
                                  selectmode="extended", height=6, style="Episode.Treeview")
        for name, title, width in (("episode", "Ep.", 50), ("title", "Episode", 181),
                                   ("technical", "Technical details", 165), ("action", "", 25)):
            self.table.heading(name, text=title, anchor="w" if name in {"title", "technical"} else "center")
            self.table.column(name, width=width, minwidth=18, stretch=name == "title",
                              anchor="w" if name == "title" else "center")
        self.table.heading("#0", text="No.")
        self.table.column("#0", width=72, minwidth=52, stretch=False)
        self.configure_episode_columns()
        bar = ttk.Scrollbar(rows, command=self.table.yview)
        self.table.pack(fill="both", expand=True)
        def scroll_position(first, last):
            if float(first) <= 0 and float(last) >= 1:
                if bar.winfo_manager():
                    bar.pack_forget()
            elif not bar.winfo_manager():
                bar.pack(side="right", fill="y", before=self.table)
            bar.set(first, last)
        self.table.configure(yscrollcommand=scroll_position)
        tk.Frame(self, height=1, background="#e9edf5", takefocus=False).pack(fill="x", pady=(10, 0))
        self.hint.pack(anchor="w", padx=(5, 0), pady=(13, 0))
        self.table.bind("<<TreeviewSelect>>", self.selection_changed)
        self.table.bind("<Escape>", lambda _: self.on_back())
        self.table.bind("<Return>", self.open_current)
        self.table.bind("<Double-1>", self.open_at)
        self.table.bind("<Button-1>", self.action_at)
        self.table.bind("<Configure>", self.resize_specs)
        self.table.bind("<Button-3>", self.popup_at)
        self.table.bind("<Shift-F10>", lambda _: self.on_menu(self.table.winfo_rootx() + 12,
                                                               self.table.winfo_rooty() + 25))
        if self.tk.call("tk", "windowingsystem") == "aqua":
            for sequence in ("<Button-2>", "<Control-Button-1>"):
                self.table.bind(sequence, self.popup_at)

    def set_show(self, group, busy, details=None):
        self.busy = busy
        if self.group == group and self.details == details:
            self.update_selection()
            return
        old_key = self.group.key if self.group else None
        self.group = group
        self.details = details
        count = group.episode_count
        drives = len(group.drives)
        self.title.configure(text=f"  {group.title}")
        summary = f"{count} {'episode' if count == 1 else 'episodes'} / {drives} {'drive' if drives == 1 else 'drives'}"
        if details:
            summary += "".join(f"  /  {part}" for part in (details.year, details.genre) if part)
        self.subtitle.configure(text=summary)
        seasons = tuple(dict.fromkeys(season_label(cover) for cover in group.episodes))
        self.season_filter.configure(values=(ALL, *seasons))
        if group.key != old_key or self.season.get() not in (ALL, *seasons):
            self.season.set(ALL)
        self.show_season()

    def show_season(self):
        self.table.delete(*self.table.get_children())
        self.visible_rows.clear()
        self.visible_covers.clear()
        self.row_badges.clear()
        season = self.season.get()
        self.table.column("#0", width=69 if season == ALL else 52)
        for cover in self.group.episodes:
            if season != ALL and season_label(cover) != season:
                continue
            season_key, episode_key, *_ = episode_order(cover)
            number = f"E{episode_key[1]:02d}" if episode_key[0] == 0 else "-"
            if season == ALL and season_key[0] == 0 and episode_key[0] == 0:
                number = f"S{season_key[1]:02d}{number}"
            artwork = self.episode_art.badge(number)
            item = self.table.insert("", "end", text=number,
                                     values=self.episode_values(number, cover),
                                     image=artwork if artwork is not None else "")
            if artwork is not None:
                self.row_badges[item] = artwork
            self.visible_rows[item] = cover.item
            self.visible_covers[item] = (number, cover)
        self.table.configure(height=max(1, min(len(self.visible_rows), 3)))
        self.update_selection()
        self.on_select()

    def episode_values(self, number, cover):
        stream = " / ".join(tag.label for tag in cover.technical if tag.source == "File stream")
        hints = " / ".join(tag.label for tag in cover.technical if tag.source != "File stream")
        specs = "  |  ".join(value for value in (stream, f"{hints} (hint)" if hints else "") if value)
        details = f"{cover.title}\n{cover.drive}"
        if specs and not self.wide_specs:
            details += "\n" + specs
        return number, details, specs, "..."

    def resize_specs(self, event):
        wide = event.width >= 425
        if wide == self.wide_specs:
            return
        self.wide_specs = wide
        self.configure_episode_columns()
        for item, (number, cover) in self.visible_covers.items():
            self.table.item(item, values=self.episode_values(number, cover))

    def configure_episode_columns(self):
        compact_badges = self.episode_art.available
        columns = tuple(([] if compact_badges else ["episode"]) + ["title"]
                        + (["technical"] if self.wide_specs else []) + ["action"])
        self.table.configure(show=("tree headings" if self.wide_specs else "tree") if compact_badges
                             else ("headings" if self.wide_specs else ""),
                             displaycolumns=columns,
                             style="Compact.Episode.Treeview" if compact_badges else "Episode.Treeview")

    def selection(self):
        return [self.visible_rows[item] for item in self.table.selection() if item in self.visible_rows]

    def selection_changed(self, _):
        self.update_selection()
        self.on_select()

    def update_selection(self):
        if self.fetch is not None:
            self.fetch.configure(state="disabled" if self.busy else "normal")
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

    def action_at(self, event):
        columns = self.table["displaycolumns"]
        action_column = f"#{len(columns)}"
        if self.table.identify_column(event.x) == action_column:
            return self.popup_at(event)

    def popup_at(self, event):
        item = self.table.identify_row(event.y)
        if item:
            if item not in self.table.selection():
                self.table.selection_set(item)
            self.table.focus(item)
            self.on_menu(event.x_root, event.y_root)
        return "break"
