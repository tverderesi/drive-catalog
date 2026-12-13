"""Explicit TVmaze review for either one show profile or its episodes."""

import tkinter as tk
from tkinter import messagebox, ttk
import webbrowser

from app.application.jobs import BackgroundJob


def open_show_episode_lookup(parent, service, group, on_saved, *, show_only=False):
    panel = tk.Toplevel(parent)
    panel.title("Look up show info" if show_only else "Fetch metadata for all episodes")
    panel.geometry("850x650")
    panel.minsize(680, 545)
    panel.transient(parent)
    panel.grab_set()
    frame = ttk.Frame(panel, padding=16)
    frame.pack(fill="both", expand=True)
    heading = "Show information" if show_only else "Episode metadata"
    ttk.Label(frame, text=f"{heading} for {group.title}", font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
    scope = ("Review the title, year, genres, description and cover. Episode metadata and files stay unchanged."
             if show_only else "Review the episode matches across all cataloged drives. Original files, artwork, "
                               "show names and episode numbers stay unchanged.")
    ttk.Label(frame, text="Choose a TVmaze show. Only the title you search for and the chosen TVmaze "
              f"show ID are sent. {scope}", wraplength=630).pack(anchor="w", pady=(6, 10))
    search_row = ttk.Frame(frame)
    search_row.pack(fill="x")
    title = tk.StringVar(panel, value=group.title)
    query = ttk.Entry(search_row, textvariable=title)
    query.pack(side="left", fill="x", expand=True, padx=(0, 6))

    def table(columns, height, fill):
        area = ttk.Frame(frame)
        area.pack(fill=fill, expand=fill == "both", pady=(8, 0))
        tree = ttk.Treeview(area, show="headings", height=height,
                            selectmode="browse", columns=tuple(item[0] for item in columns))
        for name, heading, width in columns:
            tree.heading(name, text=heading)
            tree.column(name, width=width, stretch=name in {"title", "result"})
        bar = ttk.Scrollbar(area, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        return tree

    results = table((("title", "TVmaze show", 440), ("date", "Premiered", 100),
                     ("id", "TVmaze ID", 90)), 4, "x")
    preview = (None if show_only else table(
        (("episode", "Episode", 85), ("drive", "Drive", 100), ("title", "Current title", 210),
         ("result", "New title or reason skipped", 235)), 6, "both"))
    detail_area = ttk.Frame(frame)
    detail_area.pack(fill="both" if show_only else "x", expand=show_only, pady=(6, 0))
    details = tk.Text(detail_area, wrap="word", height=9 if show_only else 3, state="disabled")
    details.pack(side="left", fill="both", expand=True)
    cover_preview = ttk.Label(detail_area) if show_only else None
    if cover_preview is not None:
        cover_preview.pack(side="right", padx=(8, 0))

    status = tk.StringVar(panel, value="Search TVmaze, then choose the correct show.")
    ttk.Label(frame, textvariable=status, wraplength=630).pack(anchor="w", pady=(6, 0))
    controls = ttk.Frame(frame)
    controls.pack(fill="x", pady=(6, 0))
    state = {"active": False, "job_after": None, "matches": (), "plan": None, "selection": (), "saving": False}

    def show_detail(text):
        details.configure(state="normal")
        details.delete("1.0", "end")
        details.insert("1.0", text)
        details.configure(state="disabled")

    def controls_state():
        active = state["active"]
        search_button.configure(state="disabled" if active else "normal")
        query.configure(state="disabled" if active else "normal")
        close_button.configure(state="disabled" if state["saving"] else "normal")
        preview_button.configure(state="normal" if results.selection() and not active else "disabled")
        current = state["selection"] == results.selection()
        plan = state["plan"]
        can_save = current and plan is not None and (show_only or plan.matched_count) and not active
        save_button.configure(state="normal" if can_save else "disabled")

    def invalidate(*_):
        state["plan"] = None
        if preview is not None:
            preview.delete(*preview.get_children())
        if cover_preview is not None:
            cover_preview.configure(image="")
            cover_preview.image = None
        show_detail("")
        controls_state()

    def run(work, done):
        state["active"] = True
        controls_state()
        job = BackgroundJob(lambda _: work())

        def poll():
            state["job_after"] = None
            _, result = job.poll()
            if result is None:
                state["job_after"] = panel.after(60, poll)
                return
            state["active"] = False
            state["saving"] = False
            kind, value = result
            if kind == "error":
                status.set(str(value))
                controls_state()
            else:
                done(value)
                if panel.winfo_exists():
                    controls_state()

        state["job_after"] = panel.after(60, poll)

    def search():
        phrase = title.get().strip()
        if state["active"] or not phrase or len(phrase) > 200:
            status.set("Enter a show title of up to 200 characters.")
            return
        results.delete(*results.get_children())
        state["matches"] = ()
        invalidate()
        status.set("Searching TVmaze…")

        def done(matches):
            state["matches"] = matches
            for index, match in enumerate(matches):
                results.insert("", "end", iid=str(index), values=(match.title, match.date, match.identifier))
            status.set("Choose the correct TVmaze show, then preview." if matches else "No matching shows found.")

        run(lambda: service.search_metadata("TVmaze", phrase, "TV shows"), done)

    def fetch():
        selected = results.selection()
        if not selected or state["active"]:
            return
        match = state["matches"][int(selected[0])]
        invalidate()
        status.set("Fetching the show’s TVmaze profile…" if show_only else "Fetching the show’s episode list…")

        def done(plan):
            if results.selection() != selected:
                status.set("Show selection changed. Preview again.")
                return
            state["plan"], state["selection"] = plan, selected
            if show_only:
                info = plan.details
                cover = "Use TVmaze cover" if plan.cover else "Keep existing artwork"
                show_detail(f"TVmaze ID: {plan.provider_id}\nTitle: {info.title}\nYear: {info.year or '—'}\n"
                            f"Genres: {info.genre or '—'}\nArtwork: {cover}\n\n{info.overview}")
                if plan.cover:
                    image = tk.PhotoImage(master=panel, data=plan.cover, format="png")
                    factor = max(1, (image.height() + 179) // 180, (image.width() + 119) // 120)
                    cover_preview.image = image.subsample(factor)
                    cover_preview.configure(image=cover_preview.image)
                status.set("Review these changes before saving. Episodes will not be changed.")
                return
            for index, change in enumerate(plan.changes):
                target = change.target
                coords = target.coordinates
                number = f"S{coords[0]:02}E{coords[1]:02}" if coords else "—"
                new = dict(change.updates).get("Title", "Episode details found") if change.updates else change.skipped
                preview.insert("", "end", iid=str(index), values=(number, target.drive, target.title, new))
            status.set(f"{plan.provider_title}: {plan.matched_count} files matched; "
                       f"{len(plan.changes) - plan.matched_count} skipped. "
                       "Select a row to inspect its proposed changes.")

        preview_action = service.preview_show_info if show_only else service.preview_show_episode_metadata
        run(lambda: preview_action(group.key, match), done)

    def select_preview(_):
        selected = preview.selection()
        if not selected or not state["plan"]:
            return
        change = state["plan"].changes[int(selected[0])]
        show_detail(change.skipped or "\n".join(f"{key}: {value}" for key, value in change.updates))

    def apply():
        plan = state["plan"]
        if (not plan or (not show_only and not plan.matched_count) or state["active"]
                or results.selection() != state["selection"]):
            return
        heading = "Save show info?" if show_only else "Save episode metadata?"
        prompt = ("Save the previewed information and available cover to the show's catalog record? "
                  "Episodes and original files will not change." if show_only else
                  f"Update the previewed metadata fields in {plan.matched_count} catalog files? Existing values "
                  "for those fields will be replaced. Original files and artwork will not change.")
        if not messagebox.askyesno(heading, prompt, parent=panel):
            return
        invalidate()
        status.set("Saving reviewed changes to the catalog…")
        state["saving"] = True

        def done(_count):
            panel.destroy()
            on_saved()

        save_action = service.save_show_info if show_only else service.save_show_episode_metadata
        run(lambda: save_action(plan), done)

    def close():
        if not state["saving"]:
            panel.destroy()

    search_button = ttk.Button(search_row, text="Search TVmaze", command=search)
    search_button.pack(side="right")
    close_button = ttk.Button(controls, text="Close", command=close)
    close_button.pack(side="right")
    save_button = ttk.Button(controls, text="Save show info" if show_only else "Save reviewed metadata", command=apply, state="disabled")
    save_button.pack(side="right", padx=6)
    preview_button = ttk.Button(controls, text="Preview show info" if show_only else "Preview episode matches", command=fetch, state="disabled")
    preview_button.pack(side="right")
    ttk.Button(controls, text="TVmaze · CC BY-SA",
               command=lambda: webbrowser.open("https://www.tvmaze.com")).pack(side="left")
    query.bind("<Return>", lambda _: search())
    def clear_old_search(*_):
        state["matches"] = ()
        results.delete(*results.get_children())
        invalidate()

    def cancel_poll(event):
        if event.widget == panel and state["job_after"] is not None:
            panel.after_cancel(state["job_after"])

    title.trace_add("write", clear_old_search)
    results.bind("<<TreeviewSelect>>", invalidate)
    if preview is not None:
        preview.bind("<<TreeviewSelect>>", select_preview)
    panel.bind("<Escape>", lambda _: close())
    panel.protocol("WM_DELETE_WINDOW", close)
    panel.bind("<Destroy>", cancel_poll)
    return panel
