"""An offline-first Ask Catalog window with an optional query interpreter."""

import tkinter as tk
from tkinter import messagebox, ttk

from app.application.jobs import BackgroundJob
from app.domain.ask_catalog import clean_question, local_question
from app.infrastructure.ask_ai import PRESETS, profile, read_profile, save_profile, translate
from app.infrastructure.connection_credentials import CredentialStoreError
from app.infrastructure.mcp_catalog import CatalogReadError, list_drives, search_files
from app.ui.library_style import INK, PANEL, round_frame


def open_ai_settings(parent, config_path, credentials):
    dialog = tk.Toplevel(parent)
    dialog.title("Ask Catalog AI connection")
    dialog.transient(parent)
    restore_grab = parent.grab_current() is parent
    if restore_grab:
        dialog.grab_set()

        def on_close(event):
            if event.widget is dialog and parent.winfo_exists():
                parent.grab_set()

        dialog.bind("<Destroy>", on_close)
    dialog.bind("<Escape>", lambda _: dialog.destroy())
    content = ttk.Frame(dialog, padding=20, style="Inspector.TFrame")
    content.pack(fill="both", expand=True)
    saved = read_profile(config_path)
    preset = tk.StringVar(dialog, "Custom")
    endpoint = tk.StringVar(dialog, saved.endpoint if saved else "")
    model = tk.StringVar(dialog, saved.model if saved else "")
    key = tk.StringVar(dialog)
    status = tk.StringVar(dialog, "Optional. Use a model ID provided by your AI service.")
    ttk.Label(content, text="AI connection", style="Inspector.Title.TLabel").pack(anchor="w")
    ttk.Label(content, text="Optional model for interpreting your catalog searches.",
              style="Inspector.Hint.TLabel").pack(anchor="w", pady=(2, 13))
    selector = ttk.Combobox(content, textvariable=preset, values=("Custom", *PRESETS), state="readonly")
    selector.pack(anchor="w", fill="x")
    selector.bind("<<ComboboxSelected>>", lambda _: endpoint.set(PRESETS[preset.get()]) if preset.get() in PRESETS else None)
    for label, variable, secret in (
        ("OpenAI-compatible base URL", endpoint, ""),
        ("Model ID", model, ""),
        ("Optional API key", key, "*"),
    ):
        ttk.Label(content, text=label, style="Inspector.TLabel").pack(anchor="w", pady=(7, 2))
        ttk.Entry(content, textvariable=variable, show=secret, width=58).pack(fill="x")
    ttk.Label(content, text="Only the endpoint and model go in settings. Save the key to your system vault or keep it in memory until you quit.",
              style="Inspector.Hint.TLabel", wraplength=440).pack(anchor="w", pady=(9, 3))
    ttk.Label(content, textvariable=status, style="Inspector.Hint.TLabel", wraplength=440).pack(anchor="w", pady=(3, 6))
    buttons = ttk.Frame(content)
    buttons.pack(fill="x")

    def persist(session_only=False):
        active_key = key.get().strip()
        try:
            selected = profile(endpoint.get(), model.get())
            if session_only and not active_key:
                raise ValueError("Enter an API key to use it for this session.")
            if not session_only and active_key:
                credentials.save(selected.credential_slot, (active_key,))
            save_profile(config_path, selected)
            if session_only:
                credentials.save_for_session(selected.credential_slot, (active_key,))
        except CredentialStoreError:
            status.set("Couldn’t save the key to your system vault. Choose Use for this session to keep it only in memory.")
            return
        except (ValueError, OSError) as error:
            status.set(str(error) if not isinstance(error, OSError) else "The connection settings could not be saved.")
            return
        key.set("")
        dialog.destroy()

    def forget():
        try:
            selected = profile(endpoint.get(), model.get())
        except ValueError as error:
            status.set(str(error))
            return
        cleared = credentials.clear_session(selected.credential_slot)
        key.set("")
        try:
            credentials.forget(selected.credential_slot)
        except CredentialStoreError:
            status.set(("Session key cleared. " if cleared else "") + "Could not check or remove the vault key.")
        else:
            status.set("Key removed for this endpoint.")

    ttk.Button(buttons, text="Save connection", style="Inspector.Tool.TButton", command=persist).pack(side="right")
    ttk.Button(buttons, text="Use for this session", command=lambda: persist(session_only=True)).pack(side="right", padx=6)
    ttk.Button(buttons, text="Forget key", command=forget).pack(side="left")
    ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="left", padx=6)
    return dialog


def open_ask_catalog(parent, database, config_path, credentials, ai_translate=translate):
    panel = tk.Toplevel(parent)
    panel.title("Ask Catalog")
    panel.transient(parent)
    panel.geometry("780x590")
    panel.minsize(560, 475)
    frame = ttk.Frame(panel, padding=16, style="Inspector.TFrame")
    frame.pack(fill="both", expand=True)
    header = ttk.Frame(frame, style="Inspector.TFrame")
    header.pack(fill="x")
    ttk.Label(header, text="Ask Catalog", style="Inspector.Title.TLabel").pack(side="left")
    ttk.Button(header, text="AI settings", style="Inspector.Tool.TButton",
               command=lambda: open_ai_settings(panel, config_path, credentials)).pack(side="right")
    ttk.Label(frame, text="Local search is always offline. AI can interpret the text you approve, but never sees the results.",
              style="Inspector.Hint.TLabel", wraplength=600).pack(anchor="w", pady=(5, 8))
    style = ttk.Style(panel)
    round_frame(style, "AskTranscript", "#ffffff", "#dbe5f1")
    transcript_card = ttk.Frame(frame, style="AskTranscript.TFrame", padding=(10, 7))
    transcript_card.pack(fill="x")
    transcript = tk.Text(transcript_card, wrap="word", height=6, state="disabled", relief="flat",
                         borderwidth=0, highlightthickness=0, background="#ffffff",
                         foreground=INK, font="TkDefaultFont", spacing3=4)
    transcript.pack(fill="x")
    log = []

    def say(who, text):
        log.append(f"{who}: {text}")
        del log[:-20]
        transcript.configure(state="normal")
        transcript.delete("1.0", "end")
        transcript.insert("1.0", "\n\n".join(log))
        transcript.configure(state="disabled")
        transcript.see("end")

    say("Catalog", 'Try “Which drive has Jurassic Park?” or “List my drives.”')
    style.configure("Ask.Library.Treeview", rowheight=28, borderwidth=0, relief="flat",
                    bordercolor=PANEL, lightcolor=PANEL, darkcolor=PANEL)
    style.map("Ask.Library.Treeview", background=[("selected", "#e4effe")],
              foreground=[("selected", INK)])
    ttk.Label(frame, text="LOCAL RESULTS", style="Inspector.Caption.TLabel").pack(anchor="w", pady=(12, 4))
    result_frame = ttk.Frame(frame, style="Inspector.TFrame")
    result_frame.pack(fill="both", expand=True)
    table = ttk.Treeview(result_frame, columns=("drive", "path", "category"), show="headings",
                         height=5, selectmode="browse", style="Ask.Library.Treeview")
    for column, title, width in (("drive", "Drive", 112), ("path", "Saved location", 370), ("category", "Type", 113)):
        table.heading(column, text=title)
        table.column(column, width=width, stretch=column == "path")
    scrollbar = ttk.Scrollbar(result_frame, command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)
    selected_location = tk.StringVar(panel, "")
    ttk.Label(frame, textvariable=selected_location, style="Inspector.Hint.TLabel", wraplength=580).pack(
        anchor="w", pady=(6, 0))
    entry_frame = ttk.Frame(frame)
    entry_frame.pack(fill="x", pady=(12, 0))
    question = tk.StringVar(panel)
    entry = ttk.Entry(entry_frame, textvariable=question)
    entry.pack(side="left", fill="x", expand=True)
    pending = False
    poll_id = None

    def cancel_ui_poll(event):
        nonlocal poll_id
        if event.widget is panel and poll_id is not None:
            panel.after_cancel(poll_id)
            poll_id = None

    panel.bind("<Destroy>", cancel_ui_poll)

    def selection(_=None):
        rows = table.selection()
        if not rows:
            selected_location.set("")
            return
        drive, path, category = tuple(map(str, table.item(rows[0], "values")))
        selected_location.set(f"{drive} / {path}" if path else drive)

    def copy_location(_=None):
        if value := selected_location.get():
            panel.clipboard_clear()
            panel.clipboard_append(value)

    table.bind("<<TreeviewSelect>>", selection)
    table.bind("<Double-1>", copy_location)

    def results(intent):
        table.delete(*table.get_children())
        selected_location.set("")
        try:
            if intent.kind == "drives":
                found = list_drives(database, 50)
                for drive in found["drives"]:
                    table.insert("", "end", values=(drive, "", "Drive"))
                count = len(found["drives"])
                say("Catalog", f"{count} cataloged drive{'s' if count != 1 else ''} found.")
            else:
                found = search_files(database, intent.query, None, 40)
                for row in found["files"]:
                    table.insert("", "end", values=(row["drive"], row["relative_path"], row["category"]))
                count = len(found["files"])
                say("Catalog", f"{count} local matches for “{intent.query}”." if count else
                    f"No local results for “{intent.query}”. Try part of the saved title or file name.")
            if found["truncated"]:
                say("Catalog", "More results exist. Use a narrower title or filename.")
        except CatalogReadError as error:
            say("Catalog", str(error))

    def ask_local(_=None):
        if pending:
            return "break"
        try:
            q = clean_question(question.get())
            intent = local_question(q)
        except ValueError as error:
            say("Catalog", str(error))
            return "break"
        question.set("")
        say("You", q)
        results(intent)
        return "break"

    def ask_ai():
        nonlocal pending, poll_id
        if pending:
            return
        config = read_profile(config_path)
        if config is None:
            say("Catalog", "Set an optional AI endpoint and model first, or search locally.")
            return
        try:
            q = clean_question(question.get())
        except ValueError as error:
            say("Catalog", str(error))
            return
        consent = f"Endpoint: {config.endpoint}\nModel: {config.model}\n\nQuestion:\n{q}\n\nOnly the text shown above is sent. Catalog results, file contents, and stored locations are not attached."
        if not messagebox.askyesno("Send question to AI?", consent, parent=panel):
            return
        question.set("")
        say("You", q)
        say("Catalog", "Asking the configured model to interpret the question…")
        pending = True
        ai.state(["disabled"])
        local.state(["disabled"])

        def work(_):
            try:
                credentials_found = credentials.read_effective(config.credential_slot)
            except CredentialStoreError:
                # Local servers do not need an API key. A remote server can
                # still reject an uncredentialed request without exposing data.
                credentials_found = None
            return ai_translate(config, q, credentials_found[0] if credentials_found else "")

        job = BackgroundJob(work)

        def poll():
            nonlocal pending, poll_id
            poll_id = None
            if not panel.winfo_exists():
                return
            _, value = job.poll()
            if value is None:
                poll_id = panel.after(80, poll)
                return
            pending = False
            ai.state(["!disabled"])
            local.state(["!disabled"])
            kind, outcome = value
            if kind == "complete":
                results(outcome)
            else:
                say("Catalog", str(outcome) if isinstance(outcome, (OSError, ValueError))
                    else "The AI request failed. Local search is still available.")

        poll_id = panel.after(80, poll)

    local = ttk.Button(entry_frame, text="Search locally", command=ask_local, style="Inspector.Tool.TButton")
    local.pack(side="left", padx=6)
    ai = ttk.Button(entry_frame, text="Use AI", command=ask_ai, style="Inspector.Tool.TButton")
    ai.pack(side="left")
    ttk.Button(frame, text="Copy selected location", command=copy_location, style="Inspector.Tool.TButton").pack(anchor="e", pady=(8, 0))
    entry.bind("<Return>", ask_local)
    panel.bind("<Escape>", lambda _: panel.destroy())
    entry.focus_set()
    return panel
