from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
import unittest

from app.infrastructure.connection_credentials import ConnectionCredentials, CredentialStoreError
from app.ui.library_preferences import LibraryPreferences, open_preferences


class MemoryVault:
    def __init__(self):
        self.values = {}
        self.calls = []

    def get_password(self, service, user):
        self.calls.append(("read", service))
        return self.values.get((service, user))

    def set_password(self, service, user, value):
        self.calls.append(("write", service))
        self.values[(service, user)] = value

    def delete_password(self, service, user):
        del self.values[(service, user)]


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class ConnectionCredentialsTests(unittest.TestCase):
    def test_save_read_and_forget_in_separate_provider_slots(self):
        vault = MemoryVault()
        first = ConnectionCredentials(lambda: vault)
        first.save("tmdb", ("fixture.read.token",))
        first.save("trakt", ("fixture-client", "fixture-access"))
        second = ConnectionCredentials(lambda: vault)
        self.assertEqual(second.read("tmdb"), ("fixture.read.token",))
        self.assertEqual(second.read("trakt"), ("fixture-client", "fixture-access"))
        second.forget("tmdb")
        self.assertIsNone(first.read("tmdb"))
        self.assertEqual(len(vault.values), 1)
        second.forget("tmdb")

    def test_blank_invalid_credentials_and_unavailable_store_do_not_write(self):
        vault = MemoryVault()
        store = ConnectionCredentials(lambda: vault)
        for values in (("",), ("secret\nvalue",), ("x" * 1250,)):
            with self.assertRaises(ValueError):
                store.save("tmdb", values)
        self.assertFalse(vault.calls)
        with self.assertRaisesRegex(CredentialStoreError, "unavailable"):
            ConnectionCredentials(lambda: None).save("tmdb", ("fixture-only",))

    def test_vault_errors_do_not_expose_credentials(self):
        class FailingVault(MemoryVault):
            def set_password(self, service, user, value):
                raise RuntimeError(value)

        with self.assertRaises(CredentialStoreError) as error:
            ConnectionCredentials(FailingVault).save("tmdb", ("fixture-secret-do-not-echo",))
        self.assertNotIn("fixture-secret", str(error.exception))

    def test_preferences_confirm_masked_input_and_keep_secrets_out_of_library_settings(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Connections screen proof needs a Tk display")
        self.addCleanup(root.destroy)
        vault = MemoryVault()
        store = ConnectionCredentials(lambda: vault)
        updates = []
        library_saves = []
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            panel = open_preferences(root, LibraryPreferences(), library_saves.append, store, updates.append)
            root.update()
            notebook = next(child for child in descendants(panel) if isinstance(child, ttk.Notebook))
            notebook.select(1)
            root.update()
            entries = [child for child in descendants(panel) if isinstance(child, ttk.Entry) and child.cget("show")]
            self.assertEqual(len(entries), 2)  # TMDB and Trakt tokens; the client ID is public.
            self.assertTrue(all(child.get() == "" for child in entries))
            self.assertEqual(vault.calls, [])
            buttons = {child.cget("text"): child for child in descendants(panel) if isinstance(child, ttk.Button)}
            entries[0].insert(0, "fixture-token")
            buttons["Save TMDB"].invoke()
            self.assertEqual(entries[0].get(), "")
            self.assertEqual(store.read("tmdb"), ("fixture-token",))
            self.assertEqual(updates, ["tmdb"])
            self.assertFalse(library_saves)
            self.assertEqual(list(directory.iterdir()), [])
            panel.destroy()
            panel = open_preferences(root, LibraryPreferences(), library_saves.append, store, updates.append)
            root.update()
            entries = [child for child in descendants(panel) if isinstance(child, ttk.Entry) and child.cget("show")]
            self.assertTrue(all(child.get() == "" for child in entries))
            buttons = {child.cget("text"): child for child in descendants(panel) if isinstance(child, ttk.Button)}
            buttons["Forget TMDB"].invoke()
            self.assertIsNone(store.read("tmdb"))
            panel.destroy()

    def test_provider_dialogs_read_saved_values_only_when_requested(self):
        import os
        import time
        from types import SimpleNamespace
        from unittest.mock import patch
        from app.ui.online_lookup import open_lookup
        from app.ui.trakt_dialog import open_trakt

        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Provider connection proof needs a Tk display")
        self.addCleanup(root.destroy)
        vault = MemoryVault()
        store = ConnectionCredentials(lambda: vault)
        store.save("tmdb", ("fixture-tmdb",))
        store.save("trakt", ("fixture-client", "fixture-trakt"))
        vault.calls.clear()
        sent = []

        def button(panel, text):
            return next(child for child in descendants(panel)
                        if isinstance(child, ttk.Button) and child.cget("text") == text)

        def until(test):
            stop = time.monotonic() + 2
            while not test() and time.monotonic() < stop:
                root.update()
                time.sleep(.01)
            self.assertTrue(test())

        def search(provider, query, category, year, token):
            sent.append((provider, token))
            return []

        def trakt(client, token):
            sent.append(("Trakt", client, token))
            return SimpleNamespace(movies=(), shows=())

        service = SimpleNamespace(search_metadata=search)
        with patch.dict(os.environ, {"TMDB_READ_TOKEN": ""}):
            lookup = open_lookup(root, service, "Movies & videos", "Fixture.mkv", {},
                                 lambda *_: None, lambda: "", lambda _: self.fail("Persisted token cached in session"),
                                 saved_credentials=lambda: store.read("tmdb"))
            provider = next(widget for widget in descendants(lookup)
                            if isinstance(widget, ttk.Combobox) and "TMDB" in widget["values"])
            provider.set("TMDB")
            provider.event_generate("<<ComboboxSelected>>")
            history = open_trakt(root, fetch=trakt, saved_credentials=lambda: store.read("trakt"))
            root.update()
            self.assertEqual(vault.calls, [])
            button(lookup, "Search online").invoke()
            until(lambda: bool(sent) and not button(lookup, "Search online").instate(["disabled"]))
            self.assertEqual(sent, [("TMDB", "fixture-tmdb")])
            lookup.destroy()
            button(history, "Read from Trakt").invoke()
            until(lambda: len(sent) == 2 and not button(history, "Read from Trakt").instate(["disabled"]))
            self.assertEqual(sent[-1], ("Trakt", "fixture-client", "fixture-trakt"))
            history.destroy()
