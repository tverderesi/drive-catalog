"""Search, preview and explicitly approve an online metadata match."""
import locale
import os
import re
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser
from app.application.jobs import BackgroundJob
from app.domain.metadata import episode_coordinates, lookup_defaults
from app.infrastructure.connection_credentials import CredentialStoreError
from app.infrastructure.apple_movies import APPLE_MOVIES, storefront_code


def open_lookup(parent, service, category, relative, fields, save, get_token, set_token, saved_credentials=None):
    panel = tk.Toplevel(parent)
    panel.title('Look up online metadata')
    panel.geometry('910x700')
    panel.minsize(700, 540)
    panel.transient(parent)
    panel.grab_set()
    frame = ttk.Frame(panel, padding=16)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='Find matching metadata online', font=('TkDefaultFont', 16, 'bold')).pack(anchor='w')
    ttk.Label(frame, text='Only the search title, year and episode numbers are sent to the selected provider. No file or full file path is uploaded. Review the result before saving it locally.', wraplength=860).pack(anchor='w', pady=(5, 12))
    title, year, season, episode = lookup_defaults(relative, fields, category)
    provider = tk.StringVar(value='TVmaze' if category == 'TV shows' else APPLE_MOVIES)
    search_title, search_year = tk.StringVar(value=title), tk.StringVar(value=year)
    season_var, episode_var = tk.StringVar(value=season), tk.StringVar(value=episode)
    token = tk.StringVar(value=get_token() or os.environ.get('TMDB_READ_TOKEN', ''))
    input_area = ttk.Frame(frame)
    input_area.pack(fill='x')
    term_label = ttk.Label(input_area, text="Title")
    term_label.grid(row=0, column=0, sticky="w")
    ttk.Entry(input_area, textvariable=search_title).grid(row=0, column=1, sticky='ew', padx=6)
    ttk.Label(input_area, text='Year').grid(row=0, column=2, sticky='w')
    ttk.Entry(input_area, textvariable=search_year, width=7).grid(row=0, column=3, sticky='w', padx=6)
    ttk.Label(input_area, text='Provider').grid(row=1, column=0, sticky='w', pady=5)
    providers = ('TVmaze', 'TMDB') if category == 'TV shows' else (APPLE_MOVIES, 'TMDB')
    chooser = ttk.Combobox(input_area, textvariable=provider, values=providers, state='readonly', width=15)
    chooser.grid(row=1, column=1, sticky='w', padx=6)
    if category == 'TV shows':
        episode_box = ttk.Frame(input_area)
        episode_box.grid(row=1, column=2, columnspan=2, sticky='e')
        ttk.Label(episode_box, text='Season').pack(side='left')
        ttk.Entry(episode_box, textvariable=season_var, width=4).pack(side='left', padx=4)
        ttk.Label(episode_box, text='Episode').pack(side='left')
        ttk.Entry(episode_box, textvariable=episode_var, width=4).pack(side='left', padx=4)
    token_area = ttk.Frame(input_area)
    token_area.grid(row=2, column=0, columnspan=4, sticky='ew', pady=(3, 5))
    ttk.Label(token_area, text='TMDB Read Access Token').pack(side='left')
    ttk.Entry(token_area, textvariable=token, show='•').pack(side='left', fill='x', expand=True, padx=6)
    ttk.Button(token_area, text='Get a token…', command=lambda: webbrowser.open('https://www.themoviedb.org/settings/api')).pack(side='right')
    local_region = re.search(r"[_-]([A-Z]{2})$", locale.getlocale()[0] or "", re.ASCII)
    storefront = tk.StringVar(value=local_region[1] if local_region else "US")
    store_area = ttk.Frame(input_area)
    store_area.grid(row=2, column=0, columnspan=4, sticky="w", pady=(3, 5))
    ttk.Label(store_area, text="Apple store country").pack(side="left")
    store_entry = ttk.Entry(store_area, textvariable=storefront, width=6)
    store_entry.pack(side="left", padx=6)
    input_area.columnconfigure(1, weight=1)
    status = tk.StringVar(value='')
    results = ttk.Treeview(frame, columns=('title', 'date', 'provider'), show='headings', height=6, selectmode='browse')
    for column, heading, width in (('title', 'Title / show', 430), ('date', 'Released', 120), ('provider', 'Provider', 95)):
        results.heading(column, text=heading)
        results.column(column, width=width, stretch=column == 'title')
    result_area = ttk.Frame(frame)
    result_area.pack(fill='x', pady=(8, 4))
    results.pack(in_=result_area, side='left', fill='x', expand=True)
    scroll = ttk.Scrollbar(result_area, command=results.yview)
    scroll.pack(side='right', fill='y')
    results.configure(yscrollcommand=scroll.set)
    preview_area = ttk.Frame(frame)
    preview_area.pack(fill='both', expand=True, pady=(8, 4))
    art = ttk.Label(preview_area)
    art.pack(side='left', padx=(0, 14), anchor='n')
    text = tk.Text(preview_area, wrap='word', height=9, width=55, state='disabled')
    text.pack(side='left', fill='both', expand=True)
    preview_scroll = ttk.Scrollbar(preview_area, command=text.yview)
    preview_scroll.pack(side='right', fill='y')
    text.configure(yscrollcommand=preview_scroll.set)
    ttk.Label(frame, textvariable=status, wraplength=850).pack(anchor='w', pady=4)
    buttons = ttk.Frame(frame)
    buttons.pack(fill='x', pady=5)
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
            preview_message(f'Selected {"show" if category == "TV shows" else "movie"}: {match.title} ({match.date or "Unknown release date"})\n\n{match.overview or "No synopsis available."}\n\nChoose Preview match to fetch complete details and artwork.')

    def provider_changed(*_):
        if provider.get() == 'TMDB':
            token_area.grid()
        else:
            token_area.grid_remove()
        if provider.get() == APPLE_MOVIES:
            store_area.grid()
            term_label.configure(text="Title or iTunes ID/link")
        else:
            store_area.grid_remove()
            term_label.configure(text="Title")
        if not active:
            results.delete(*results.get_children())
            items.clear()
            reset_preview()
            preview_message('Enter a title and choose Search.')
            status.set({
                'TVmaze': 'TVmaze requires no key.',
                APPLE_MOVIES: 'No key required. For a more reliable match, paste an iTunes movie link or numeric ID.',
                'TMDB': 'TMDB uses a read access token. Enter one here for this session, or save it in Preferences → Connections.',
            }[provider.get()])

    def set_active(value):
        nonlocal active
        active = value
        search_button.configure(state='disabled' if value else 'normal')
        preview_button.configure(state='normal' if not value and results.selection() else 'disabled')
        chooser.configure(state='disabled' if value else 'readonly')
        store_entry.configure(state='disabled' if value else 'normal')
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
        options = {}
        if p == APPLE_MOVIES:
            try:
                options["storefront"] = storefront_code(storefront.get())
            except ValueError as error:
                status.set(str(error))
                return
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
                results.selection_set('0')
                reset_preview()
            else:
                if p == APPLE_MOVIES:
                    status.set('Apple returned no movies. Paste a legacy iTunes movie link or numeric ID.')
                    preview_message('No Apple title matches. You can use an iTunes movie link ending in /id… instead.')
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
        status.set('Fetching movie details…' if match.provider == APPLE_MOVIES else 'Fetching details and poster…')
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
            status.set('Review these details. Apple updates tags only; existing artwork stays.' if match.provider == APPLE_MOVIES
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
        panel.destroy()

    ttk.Button(buttons, text='Cancel', command=panel.destroy).pack(side='right')
    apply_button = ttk.Button(buttons, text='Save to catalog', command=apply, state='disabled')
    apply_button.pack(side='right', padx=6)
    preview_button = ttk.Button(buttons, text='Preview match', command=fetch, state='disabled')
    preview_button.pack(side='right', padx=6)
    search_button = ttk.Button(buttons, text='Search online', command=search)
    search_button.pack(side='left')
    credits = ttk.Frame(frame)
    credits.pack(fill='x', pady=(7, 0))
    logo_path = Path(__file__).resolve().parents[1] / 'assets' / 'tmdb-logo.png'
    if logo_path.is_file():
        credits.image = tk.PhotoImage(master=panel, file=str(logo_path))
        ttk.Label(credits, image=credits.image).pack(side='left', padx=(0, 8))
    ttk.Label(credits, text='This product uses the TMDB API but is not endorsed or certified by TMDB.\nTVmaze data: CC BY-SA.', wraplength=580).pack(side='left')
    ttk.Button(credits, text='TMDB', command=lambda: webbrowser.open('https://www.themoviedb.org')).pack(side='right')
    ttk.Button(credits, text='TVmaze', command=lambda: webbrowser.open('https://www.tvmaze.com')).pack(side='right', padx=4)
    for value in (season_var, episode_var, token):
        value.trace_add('write', reset_preview)
    chooser.bind('<<ComboboxSelected>>', provider_changed)
    storefront.trace_add('write', provider_changed)
    results.bind('<<TreeviewSelect>>', reset_preview)
    results.bind('<Double-1>', lambda _: fetch())
    provider_changed()
    return panel
