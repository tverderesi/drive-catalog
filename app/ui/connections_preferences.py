"""Preferences for optional metadata and watched-history connections."""

from threading import Event
import tkinter as tk
from tkinter import ttk

from app.application.jobs import BackgroundJob
from app.infrastructure.trakt import TraktError
from app.infrastructure.trakt_oauth import REDIRECT_URI, authorize_trakt
from app.infrastructure.connection_credentials import CredentialStoreError


def add_connections_tab(notebook, credentials, on_change, *, authorize=authorize_trakt):
    tab = ttk.Frame(notebook, padding=16, style="Inspector.TFrame")
    notebook.add(tab, text="Connections")
    hint = ("TVmaze needs no key. Optional TMDB and Trakt credentials are stored on this device "
            "in macOS Keychain or Windows Credential Manager. Saving does not connect to a provider.")
    ttk.Label(tab, text=hint, style="Inspector.Hint.TLabel", wraplength=385).pack(anchor="w", pady=(1, 10))
    status = tk.StringVar(tab)

    def provider_group(key, title, labels):
        box = ttk.LabelFrame(tab, text=title, padding=8)
        box.pack(fill="x", pady=(0, 8))
        values = [tk.StringVar(box) for _ in labels]
        for row, (label, value) in enumerate(zip(labels, values)):
            ttk.Label(box, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=2)
            ttk.Entry(box, textvariable=value, show="" if key == "trakt" and row == 0 else "*", width=28).grid(row=row, column=1, sticky="ew")
        box.columnconfigure(1, weight=1)

        def save():
            try:
                credentials.save(key, [value.get() for value in values])
            except (CredentialStoreError, ValueError) as err:
                status.set(str(err))
                return
            for value in values:
                value.set("")
            on_change(key)
            status.set(f"{title} credentials saved in the system credential store.")

        def forget():
            try:
                credentials.forget(key)
            except CredentialStoreError as err:
                status.set(str(err))
                return
            for value in values:
                value.set("")
            on_change(key)
            status.set(f"Saved {title} credentials removed from this device.")

        actions = ttk.Frame(box)
        actions.grid(row=len(labels), column=0, columnspan=2, sticky="e", pady=(7, 0))
        forget_button = ttk.Button(actions, text=f"Forget {title}", command=forget)
        forget_button.pack(side="right")
        save_button = ttk.Button(actions, text=f"Save {title}" if key == "tmdb" else "Save manual token", command=save)
        save_button.pack(side="right", padx=(0, 6))
        if key != "trakt":
            return
        setup = ttk.Frame(box)
        setup.grid(row=len(labels) + 1, column=0, columnspan=2, sticky="ew", pady=(8, 3))
        ttk.Label(setup, text="Redirect URI for your Trakt development app:",
                  style="Inspector.Hint.TLabel").pack(anchor="w")
        uri = tk.StringVar(setup, value=REDIRECT_URI)
        ttk.Entry(setup, textvariable=uri, state="readonly", width=42).pack(fill="x")
        pending = None

        def cancel():
            if pending is not None:
                pending.set()

        def poll(job, signal):
            nonlocal pending
            _, result = job.poll()
            if result is None:
                box.after(100, lambda: poll(job, signal))
                return
            pending = None
            for button in (save_button, forget_button, connect_button):
                button.state(["!disabled"])
            cancel_button.state(["disabled"])
            if signal.is_set():
                status.set("Trakt sign-in canceled.")
                return
            kind, value = result
            if kind != "complete":
                status.set(str(value) if isinstance(value, TraktError) else "Trakt sign-in could not be completed.")
                return
            try:
                credentials.save("trakt", value)
            except (CredentialStoreError, ValueError) as err:
                status.set(str(err))
                return
            for field in values:
                field.set("")
            on_change("trakt")
            status.set("Trakt connected. Open Integrations → Trakt watched history to read it.")

        def connect():
            nonlocal pending
            if pending is not None:
                return
            client = values[0].get().strip()
            if not client:
                status.set("Enter the Client ID from your Trakt development app.")
                return
            pending = signal = Event()
            for button in (save_button, forget_button, connect_button):
                button.state(["disabled"])
            cancel_button.state(["!disabled"])
            status.set("Approve Drive Catalog in your browser, then return here.")
            job = BackgroundJob(lambda _: authorize(client, signal))
            box.after(100, lambda: poll(job, signal))

        connect_button = ttk.Button(setup, text="Connect to Trakt", command=connect)
        connect_button.pack(side="left", pady=(5, 0))
        cancel_button = ttk.Button(setup, text="Cancel sign-in", command=cancel, state="disabled")
        cancel_button.pack(side="right", pady=(5, 0))
        box.bind("<Destroy>", lambda event: cancel() if event.widget is box else None)

    provider_group("tmdb", "TMDB", ("API Read Access Token",))
    provider_group("trakt", "Trakt", ("Trakt client ID", "OAuth access token"))
    ttk.Label(tab, textvariable=status, style="Inspector.Hint.TLabel", wraplength=385).pack(anchor="w", pady=(2, 0))
    return tab
