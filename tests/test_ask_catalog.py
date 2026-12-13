from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from app.domain.ask_catalog import CatalogQuestion, local_question, model_question
from app.infrastructure.ask_ai import profile, read_profile, save_profile, translate
from app.infrastructure.connection_credentials import ConnectionCredentials
from app.infrastructure.database import initialize, open_db
from app.ui.ask_catalog import open_ai_settings, open_ask_catalog
from app.ui.window import Catalog


def nodes(widget):
    for child in widget.winfo_children():
        yield child
        yield from nodes(child)


class AskCatalogTests(unittest.TestCase):
    def test_local_and_bounded_ai_intents(self):
        self.assertEqual(local_question("Which drive has Jurassic Park?"), CatalogQuestion("search", "Jurassic Park"))
        self.assertEqual(local_question("List my drives?"), CatalogQuestion("drives"))
        self.assertEqual(local_question('Onde está “A Chegada”?'), CatalogQuestion("search", "A Chegada"))
        self.assertEqual(model_question('```json\n{"kind":"search","query":"Fixture"}\n```'),
                         CatalogQuestion("search", "Fixture"))
        for invalid in ('{"kind":"delete","query":"Fixture"}', '{"kind":"drives","query":"","action":"upload"}',
                        '{"kind":"search","query":"wrong\\nline"}', 'not-json'):
            with self.assertRaises(ValueError):
                model_question(invalid)

    def test_profile_separates_keys_from_config_and_binds_to_endpoint(self):
        a = profile("https://api.example.test/v1", "test-model")
        b = profile("http://127.0.0.1:11434/v1", "test:local")
        self.assertNotEqual(a.credential_slot, b.credential_slot)
        self.assertEqual(a.endpoint, "https://api.example.test/v1/chat/completions")
        for invalid in ("http://outside.example/v1", "https://token@outside.example/v1",
                        "https://outside.example/v1?key=secret", "file:///tmp/model"):
            with self.assertRaises(ValueError):
                profile(invalid, "test")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "connection.json"
            save_profile(path, b)
            self.assertEqual(read_profile(path), b)
            self.assertEqual(set(json.loads(path.read_text())), {"endpoint", "model"})

    def test_generic_http_client_sends_only_the_approved_question_and_refuses_redirects(self):
        calls = []
        class LocalModel(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path, self.headers.get("Authorization"), payload))
                if self.path.startswith("/redirect"):
                    self.send_response(307)
                    self.send_header("Location", "/another/chat/completions")
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"choices":[{"message":{"content":"{\\"kind\\":\\"search\\",\\"query\\":\\"Fixture\\"}"}}]}')

            def log_message(self, *_):
                pass

        with HTTPServer(("127.0.0.1", 0), LocalModel) as server:
            runner = Thread(target=server.serve_forever, daemon=True)
            runner.start()
            try:
                endpoint = f"http://127.0.0.1:{server.server_port}"
                intent = translate(profile(endpoint + "/v1", "local-model"), "Find Fixture?", "fixture-secret")
                self.assertEqual(intent, CatalogQuestion("search", "Fixture"))
                with self.assertRaisesRegex(OSError, "redirected"):
                    translate(profile(endpoint + "/redirect", "local-model"), "Find Fixture?", "fixture-secret")
            finally:
                server.shutdown()
                runner.join(2)
        self.assertEqual([p for p, _, _ in calls], ["/v1/chat/completions", "/redirect/chat/completions"])
        _, auth, payload = calls[0]
        self.assertEqual(auth, "Bearer fixture-secret")
        self.assertEqual(payload["messages"][1], {"role": "user", "content": "Find Fixture?"})
        self.assertEqual(set(payload), {"messages", "model", "stream"})
        self.assertNotIn("fixture-secret", json.dumps(payload))

    def test_vault_failure_then_explicit_session_key(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Ask Catalog screen proof needs a display")
        self.addCleanup(root.destroy)
        creds = ConnectionCredentials(lambda: None)
        with TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "ask.json"
            dialog = open_ai_settings(root, cfg, creds)
            selector, *fields = [w for w in nodes(dialog) if isinstance(w, ttk.Entry)]
            fields[0].insert(0, "https://api.example.test/v1")
            fields[1].insert(0, "fake-model")
            fields[2].insert(0, "fixture-session-key")
            buttons = {w["text"]: w for w in nodes(dialog) if isinstance(w, ttk.Button)}
            buttons["Save connection"].invoke()
            self.assertTrue(dialog.winfo_exists())
            self.assertFalse(cfg.exists())
            buttons["Use for this session"].invoke()
            self.assertFalse(dialog.winfo_exists())
            self.assertNotIn("fixture-session-key", cfg.read_text())
            slot = read_profile(cfg).credential_slot
            self.assertEqual(creds.read_effective(slot), ("fixture-session-key",))
            from app.infrastructure.connection_credentials import CredentialStoreError
            with self.assertRaises(CredentialStoreError):
                ConnectionCredentials(lambda: None).read_effective(slot)
            other = profile("https://elsewhere.example/v1", "fake-model").credential_slot
            with self.assertRaises(CredentialStoreError):
                creds.read_effective(other)
            dialog = open_ai_settings(root, cfg, creds)
            next(w for w in nodes(dialog) if isinstance(w, ttk.Button) and w["text"] == "Forget key").invoke()
            with self.assertRaises(CredentialStoreError):
                creds.read_effective(slot)
            dialog.destroy()

    def test_native_window_search_click_result_and_approve_ai_without_catalog_disclosure(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Ask Catalog screen proof needs a display")
        self.addCleanup(root.destroy)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.sqlite3"
            cfg = Path(tmp) / "ask.json"
            initialize(path)
            with closing(open_db(path)) as db, db:
                db.execute("INSERT INTO drives VALUES ('Fixture Disk', '/hidden/private/mount', 'fixture')")
                db.execute("INSERT INTO files VALUES ('Fixture Disk', 'Movies/Fixture.mkv', 4, 'fixture', 0, '')")
                db.execute("INSERT INTO file_details VALUES ('Fixture Disk', 'Movies/Fixture.mkv', '{}', NULL)")
            save_profile(cfg, profile("http://127.0.0.1:11434/v1", "fixture"))
            sent = []
            def simulate(selected, question, token):
                sent.append((selected.endpoint, question, token))
                return CatalogQuestion("search", "Fixture")

            panel = open_ask_catalog(root, path, cfg, ConnectionCredentials(lambda: None), simulate)
            root.update()
            field = next(w for w in nodes(panel) if isinstance(w, ttk.Entry))
            table = next(w for w in nodes(panel) if isinstance(w, ttk.Treeview))
            buttons = {w["text"]: w for w in nodes(panel) if isinstance(w, ttk.Button)}
            field.insert(0, "Which drive has Fixture?")
            buttons["Search locally"].invoke()
            root.update()
            self.assertEqual(sent, [])
            row, = table.get_children()
            self.assertEqual(tuple(table.item(row, "values")), ("Fixture Disk", "Movies/Fixture.mkv", "Movies & videos"))
            table.selection_set(row)
            root.update()
            buttons["Copy selected location"].invoke()
            self.assertEqual(panel.clipboard_get(), "Fixture Disk / Movies/Fixture.mkv")
            self.assertNotIn("/hidden", panel.clipboard_get())

            field.insert(0, "Find Fixture?")
            with patch("app.ui.ask_catalog.messagebox.askyesno", return_value=False):
                buttons["Use AI"].invoke()
                self.assertEqual(sent, [])
            with patch("app.ui.ask_catalog.messagebox.askyesno", return_value=True) as consent:
                buttons["Use AI"].invoke()
            self.assertIn("Find Fixture?", consent.call_args.args[1])
            stop = time.monotonic() + 2
            while buttons["Use AI"].instate(["disabled"]) and time.monotonic() < stop:
                root.update()
                time.sleep(.01)
            self.assertEqual(sent, [("http://127.0.0.1:11434/v1/chat/completions", "Find Fixture?", "")])
            self.assertEqual(len(table.get_children()), 1)
            panel.destroy()


class AskCatalogToolbarTests(unittest.TestCase):
    def test_button_opens_ask_catalog_without_changing_the_search(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Ask Catalog toolbar needs a Tk display")
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "fixture.sqlite3"
            initialize(path)
            app = None
            try:
                app = Catalog(root, path)
                root.geometry("900x550")
                root.update()
                app.search_entry.insert(0, "An existing library filter")
                self.assertTrue(app.ask_button.winfo_ismapped())
                self.assertLess(app.search_entry.winfo_rootx(), app.ask_button.winfo_rootx())
                self.assertLessEqual(app.ask_button.winfo_rootx() + app.ask_button.winfo_width(),
                                     root.winfo_rootx() + root.winfo_width())
                app.ask_button.invoke()
                root.update()
                dialog, = [item for item in root.winfo_children()
                           if isinstance(item, tk.Toplevel) and item.title() == "Ask Catalog"]
                self.assertTrue(any(isinstance(item, ttk.Button) and item.cget("text") == "Search locally"
                                    for item in nodes(dialog)))
                self.assertEqual(app.search.get(), "An existing library filter")
                dialog.destroy()
            finally:
                if app is not None:
                    app.close()
                else:
                    root.destroy()
