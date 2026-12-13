"""Search, preview and explicitly approve an online metadata match."""
import locale
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser
from app.application.jobs import BackgroundJob
from app.domain.metadata import episode_coordinates, lookup_defaults
from app.infrastructure.connection_credentials import CredentialStoreError
from app.infrastructure.wikidata_movies import LANGUAGES, WIKIDATA
from app.ui import dialog_style as ui


def open_lookup(parent, service, category, relative, fields, save, get_token, set_token, saved_credentials=None):
    panel, close = ui.dialog(parent, "Look up online metadata", geometry="900x720", minsize=(780, 610))
    frame = ui.frame(panel, padding=20)
    frame.pack(fill="both", expand=True)
    ui.header(frame, "Look up online metadata",
              "The provider receives only the search title, year and episode numbers. No file or path is sent.",
              wrap=710).pack(fill="x", pady=(0, 16))
    title, year, season, episode = lookup_defaults(relative, fields, category)
    movie = category == 'Movies & videos'
    provider = tk.StringVar(value=WIKIDATA if movie else 'TVmaze')
    search_title, search_year = tk.StringVar(value=title), tk.StringVar(value=year)
    season_var, episode_var = tk.StringVar(value=season), tk.StringVar(value=episode)
    token = tk.StringVar(value='' if movie else get_token() or os.environ.get('TMDB_READ_TOKEN', ''))
    input_area = ui.frame(frame)
    input_area.pack(fill='x')
    term_label = ui.label(input_area, text="Title or Wikidata QID" if movie else "Title")
    term_label.grid(row=0, column=0, sticky="w")
    title_entry = ttk.Entry(input_area, textvariable=search_title, style="Dialog.TEntry")
    title_entry.grid(row=0, column=1, sticky="ew", padx=8)
    ui.focus_when_ready(panel, title_entry)
    ui.label(input_area, text='Year').grid(row=0, column=2, sticky='w')
    ttk.Entry(input_area, textvariable=search_year, width=7, style="Dialog.TEntry").grid(row=0, column=3, sticky='w', padx=6)
    ui.label(input_area, text='Provider').grid(row=1, column=0, sticky='w', pady=5)
    providers = (WIKIDATA,) if movie else ('TVmaze', 'TMDB')
    chooser = ttk.Combobox(input_area, textvariable=provider, values=providers, state='readonly', width=15, style="Dialog.TCombobox")
    chooser.grid(row=1, column=1, sticky='w', padx=6)
    if category == 'TV shows':
        episode_box = ui.frame(input_area)
        episode_box.grid(row=1, column=2, columnspan=2, sticky='e')
        ui.label(episode_box, text='Season').pack(side='left')
        ttk.Entry(episode_box, textvariable=season_var, width=4, style="Dialog.TEntry").pack(side='left', padx=4)
        ui.label(episode_box, text='Episode').pack(side='left')
        ttk.Entry(episode_box, textvariable=episode_var, width=4, style="Dialog.TEntry").pack(side='left', padx=4)
    token_area = ui.frame(input_area)
    token_area.grid(row=2, column=0, columnspan=4, sticky='ew', pady=(3, 5))
    ui.label(token_area, text='TMDB Read Access Token').pack(side='left')
    ttk.Entry(token_area, textvariable=token, show='•', style="Dialog.TEntry").pack(side='left', fill='x', expand=True, padx=6)
    ui.button(token_area, text='Get a token…', command=lambda: webbrowser.open('https://www.themoviedb.org/settings/api')).pack(side='right')
    local_language = (locale.getlocale()[0] or "").replace("-", "_").split("_", 1)[0].lower()
    language = tk.StringVar(value=local_language if local_language in LANGUAGES else "en")
    language_entry = None
    if movie:
        language_area = ui.frame(input_area)
        language_area.grid(row=2, column=0, columnspan=4, sticky="w", pady=(3, 5))
        ui.label(language_area, text="Wikidata search language (en, pt, es)").pack(side="left")
        language_entry = ttk.Combobox(language_area, textvariable=language, values=("en", "pt", "es"),
                                      width=6, state="readonly", style="Dialog.TCombobox")
        language_entry.pack(side="left", padx=6)
    input_area.columnconfigure(1, weight=1)
    search_button = ui.button(input_area, text="Search online", command=lambda: search(), primary=True)
    search_button.grid(row=0, column=4, rowspan=2, sticky="ne", padx=(10, 0))
    status = tk.StringVar(value='')
    ui.label(frame, kind="Section", text="Search results").pack(anchor="w", pady=(10, 2))
    result_area = ui.frame(frame)
    result_area.pack(fill="x", pady=(4, 3))
    results = ttk.Treeview(result_area, columns=('title', 'date', 'provider'), show='headings', height=5,
                           selectmode='browse', style="Dialog.Treeview")
    for column, heading, width in (('title', 'Title / show', 430), ('date', 'Released', 120), ('provider', 'Provider', 95)):
        results.heading(column, text=heading)
        results.column(column, width=width, stretch=column == 'title')
    results.pack(side="left", fill="x", expand=True)
    scroll = ttk.Scrollbar(result_area, command=results.yview)
    scroll.pack(side='right', fill='y')
    results.configure(yscrollcommand=scroll.set)
    ui.label(frame, kind="Section", text="Match preview").pack(anchor="w", pady=(8, 2))
    preview_area = ui.frame(frame)
    preview_area.pack(fill="both", expand=True, pady=(2, 4))
    art = ui.label(preview_area)
    art.pack(side='left', padx=(0, 14), anchor='n')
    text = ui.textbox(preview_area, wrap="word", height=6, width=55, state="disabled", takefocus=True)
    ui.tab_through_text(text)
    text.pack(side='left', fill='both', expand=True)
    preview_scroll = ttk.Scrollbar(preview_area, command=text.yview)
    preview_scroll.pack(side='right', fill='y')
    text.configure(yscrollcommand=preview_scroll.set)
    ui.label(frame, textvariable=status, kind="Hint", wraplength=710).pack(anchor='w', pady=4)
    footer, buttons = ui.footer(frame)
    footer.pack(fill="x", pady=(8, 4))
    items = []
    selected_details = None
    revision = 0
    active = False

    def preview_message(message, artwork=None):
        text.configure(state='normal')
        text.delete('1.0', 'end')
        text.insert('1.0', message)
        text.configure(state='disabled')
        art.configure(image='')
        art.image = None
        if artwork:
            try:
                image = tk.PhotoImage(master=panel, data=artwork, format='png')
                factor = max(1, (max(image.width(), image.height()) + 299) // 300)
                art.image = image.subsample(factor)
                art.configure(image=art.image)
            except tk.TclError:
                pass

    def reset_preview(*_):
        nonlocal selected_details, revision
        revision += 1
        selected_details = None
        apply_button.configure(state='disabled')
        preview_button.configure(state='normal' if results.selection() and not active else 'disabled')
        selection = results.selection()
        if selection:
            match = items[int(selection[0])]
            if movie:
                preview_message(f"Selected movie: {match.title} ({match.date or 'Unknown release date'}) · {match.identifier}\n\n"
                                "Choose Preview match to verify Wikidata facts. Existing artwork stays.")
            else:
                preview_message(f"Selected show: {match.title} ({match.date or 'Unknown release date'})\n\n"
                                f"{match.overview or 'No synopsis available.'}\n\nChoose Preview match to fetch details and artwork.")

    def provider_changed(*_):
        if provider.get() == 'TMDB':
            token_area.grid()
        else:
            token_area.grid_remove()
        if not active:
            results.delete(*results.get_children())
            items.clear()
            reset_preview()
            preview_message('Enter a title and choose Search.')
            status.set({
                'TVmaze': 'TVmaze requires no key.',
                WIKIDATA: 'No key required. Search a film title or enter its Wikidata QID.',
                'TMDB': 'TMDB uses a read access token. Enter one here for this session, or save it in Preferences → Connections.',
            }[provider.get()])

    def set_active(value):
        nonlocal active
        active = value
        search_button.configure(state='disabled' if value else 'normal')
        preview_button.configure(state='normal' if not value and results.selection() else 'disabled')
        chooser.configure(state='disabled' if value else 'readonly')
        if language_entry is not None:
            language_entry.configure(state='disabled' if value else 'readonly')
        apply_button.configure(state='normal' if selected_details and not value else 'disabled')

    def run(work, done):
        set_active(True)
        job = BackgroundJob(lambda _: work())
        def poll():
            if not panel.winfo_exists():
                return
            _, result = job.poll()
            if result is None:
                panel.after(100, poll)
                return
            set_active(False)
            kind, value = result
            if kind == 'error':
                status.set(str(value))
                messagebox.showerror('Metadata lookup failed', str(value), parent=panel)
            else:
                done(value)
        panel.after(100, poll)

    def tmdb_token_for(provider_name, entered):
        if provider_name != "TMDB":
            return ""
        if entered or saved_credentials is None:
            return entered
        try:
            stored = saved_credentials()
        except CredentialStoreError as error:
            status.set(str(error))
            return None
        return stored[0] if stored else ""

    def search():
        nonlocal selected_details
        q, y, p, t = search_title.get().strip(), search_year.get().strip(), provider.get(), token.get().strip()
        if not q or (y and (len(y) != 4 or not y.isdigit())):
            status.set('Enter a title and an optional four-digit release year.')
            return
        options = {"language": language.get()} if movie else {}
        entered = t
        t = tmdb_token_for(p, entered)
        if t is None:
            return
        if p == 'TMDB' and entered:
            set_token(entered)
        results.delete(*results.get_children())
        items.clear()
        selected_details = None
        preview_message('Searching…')
        status.set(f'Searching {p}…')
        def done(matches):
            items.extend(matches)
            for index, match in enumerate(matches):
                results.insert('', 'end', iid=str(index), values=(match.title, match.date, match.provider))
            status.set(f'{len(matches)} matches. Select the correct release or show.' if matches else 'No matching titles. Try a shorter title or remove the year.')
            if matches:
                results.focus('0')
                results.focus_set()
                if movie:
                    if y and not any(match.date.startswith(y) for match in matches):
                        status.set(f'No Wikidata film matched {y}. Check the release year before selecting.')
                    preview_message('Choose the exact movie, then preview its Wikidata facts before saving.')
                else:
                    results.selection_set('0')
                    reset_preview()
            elif movie:
                status.set('No matching Wikidata films. Try an alternate title, search language, or exact QID.')
                preview_message('Only film items are shown. A Wikidata QID starts with Q followed by digits.')
            else:
                preview_message('No matches found.')
        run(lambda: service.search_metadata(p, q, category, y, t, **options), done)

    def fetch():
        nonlocal selected_details
        selection = results.selection()
        if not selection or active:
            return
        match = items[int(selection[0])]
        index = selection[0]
        request_revision = revision
        se, ep, t = season_var.get().strip(), episode_var.get().strip(), token.get().strip()
        if category == 'TV shows' and ((se or ep) and episode_coordinates(se, ep) is None):
            status.set('Enter both numeric season and episode, or leave both blank for show-level metadata.')
            return
        t = tmdb_token_for(match.provider, t)
        if t is None:
            return
        selected_details = None
        status.set('Fetching movie details…' if movie else 'Fetching details and poster…')
        def done(value):
            nonlocal selected_details
            if revision != request_revision or results.selection() != (index,):
                status.set('Selection or episode changed. Preview again to save.')
                return
            tags, artwork = value
            selected_details = tags, artwork
            heading = "Selected show" if category == "TV shows" else "Selected movie"
            description = f"{heading}: {match.title}\nProvider: {match.provider}"
            if category == "TV shows" and se and ep:
                description += f"\nRequested episode: S{int(se):02d}E{int(ep):02d}"
            description += "\n\n" + "\n".join(
                f'{("Episode title" if category == "TV shows" and se and ep and name == "Title" else name)}: {value}'
                for name, value in tags.items() if name not in {"Show", "Overview", "Metadata source"}
            )
            description += '\n\n' + tags.get('Overview', '')
            preview_message(description, artwork)
            status.set('Review these facts. Wikidata updates tags only; existing artwork stays.' if movie
                       else 'Review these details. Save to catalog will update only these tags and optionally the artwork.')
            apply_button.configure(state='normal')
        run(lambda: service.fetch_metadata(match, category, se, ep, t), done)

    def apply():
        if not selected_details or active:
            return
        tags, artwork = selected_details
        scope = 'metadata and poster' if artwork else 'metadata'
        if not messagebox.askyesno('Save online metadata?', f'Save the previewed {scope} to this catalog entry? Matching tags will be replaced. The original file will not be modified.', parent=panel):
            return
        try:
            save(tags, artwork)
        except Exception as error:
            messagebox.showerror('Unable to save metadata', str(error), parent=panel)
            return
        close()

    ui.button(buttons, text='Cancel', command=close).pack(side='right')
    apply_button = ui.button(buttons, text='Save to catalog', command=apply, state='disabled', primary=True)
    apply_button.pack(side='right', padx=6)
    preview_button = ui.button(buttons, text='Preview match', command=fetch, state='disabled')
    preview_button.pack(side='right', padx=6)
    credits = ui.frame(frame)
    credits.pack(fill='x', pady=(7, 0))
    if movie:
        ui.button(credits, text="Wikidata · CC0",
                  command=lambda: webbrowser.open("https://www.wikidata.org")).pack(side="left")
    else:
        logo_path = Path(__file__).resolve().parents[1] / 'assets' / 'tmdb-logo.png'
        if logo_path.is_file():
            credits.image = tk.PhotoImage(master=panel, file=str(logo_path))
            ui.label(credits, image=credits.image).pack(side='left', padx=(0, 8))
        ui.label(credits, text='This product uses the TMDB API but is not endorsed or certified by TMDB.\nTVmaze data: CC BY-SA.', wraplength=580).pack(side='left')
        ui.button(credits, text='TMDB', command=lambda: webbrowser.open('https://www.themoviedb.org')).pack(side='right')
        ui.button(credits, text='TVmaze', command=lambda: webbrowser.open('https://www.tvmaze.com')).pack(side='right', padx=4)
        for value in (season_var, episode_var, token):
            value.trace_add('write', reset_preview)
        chooser.bind('<<ComboboxSelected>>', provider_changed)
    if movie:
        language.trace_add('write', provider_changed)
    results.bind('<<TreeviewSelect>>', reset_preview)
    def preview_with_enter(_):
        fetch()
        return "break"

    def search_with_enter(_):
        if not active:
            search()
        return "break"

    results.bind("<Double-1>", preview_with_enter)
    results.bind("<Return>", preview_with_enter)
    title_entry.bind("<Return>", search_with_enter)
    provider_changed()
    return panel
