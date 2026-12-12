"""Preferences for optional metadata and watched-history connections."""

import tkinter as tk
from tkinter import ttk

from app.infrastructure.connection_credentials import CredentialStoreError


def add_connections_tab(notebook, credentials, on_change):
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
            ttk.Entry(box, textvariable=value, show="*", width=28).grid(row=row, column=1, sticky="ew")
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
        ttk.Button(actions, text=f"Forget {title}", command=forget).pack(side="right")
        ttk.Button(actions, text=f"Save {title}", command=save).pack(side="right", padx=(0, 6))

    provider_group("tmdb", "TMDB", ("API Read Access Token",))
    provider_group("trakt", "Trakt", ("Trakt client ID", "OAuth access token"))
    ttk.Label(tab, textvariable=status, style="Inspector.Hint.TLabel", wraplength=385).pack(anchor="w", pady=(2, 0))
    return tab
