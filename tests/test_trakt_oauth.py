from base64 import urlsafe_b64encode
from hashlib import sha256
import json
from threading import Event, Thread
import time
import tkinter as tk
from tkinter import ttk
import unittest
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen

from app.infrastructure.trakt import TraktError
from app.infrastructure.trakt_oauth import authorize_trakt
from app.ui.connections_preferences import add_connections_tab


class TraktOAuthTests(unittest.TestCase):
    def test_browser_callback_and_token_exchange(self):
        calls = []
        browser_results = []
        workers = []

        def browser(url):
            parsed = urlsplit(url)
            self.assertEqual((parsed.scheme, parsed.hostname, parsed.path),
                             ("https", "auth.trakt.tv", "/oauth/authorize"))
            params = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            calls.append(params)

            def navigate():
                for state in ("wrong-state", params["state"]):
                    url = params["redirect_uri"] + "?" + urlencode(dict(code="demo-code", state=state))
                    try:
                        with urlopen(url, timeout=2) as response:
                            browser_results.append(response.status)
                    except HTTPError as error:
                        browser_results.append(error.code)
                        error.close()

            worker = Thread(target=navigate, daemon=True)
            worker.start()
            workers.append(worker)
            return True

        def exchange(request, **_):
            self.assertEqual(request.full_url, "https://auth.trakt.tv/oauth/token")
            data = json.loads(request.data)
            self.assertEqual(set(data), {"client_id", "code", "grant_type", "redirect_uri", "code_verifier"})
            self.assertEqual((data["client_id"], data["code"], data["grant_type"]),
                             ("public-id", "demo-code", "authorization_code"))
            challenge = urlsafe_b64encode(sha256(data["code_verifier"].encode()).digest()).decode().rstrip("=")
            self.assertEqual(calls[0]["code_challenge"], challenge)
            self.assertEqual(calls[0]["code_challenge_method"], "S256")
            self.assertEqual(data["redirect_uri"], calls[0]["redirect_uri"])
            self.assertEqual(urlsplit(data["redirect_uri"]).hostname, "127.0.0.1")
            return b'{"access_token":"fake-token"}'

        self.assertEqual(authorize_trakt("public-id", Event(), open_browser=browser, fetch=exchange,
                                         port=0, wait_seconds=3), ("public-id", "fake-token"))
        workers[0].join(3)
        self.assertEqual(browser_results, [400, 200])

    def test_cancel_prevents_exchange(self):
        cancel = Event()

        def browser(_):
            cancel.set()
            return True

        with self.assertRaisesRegex(TraktError, "canceled"):
            authorize_trakt("public-id", cancel, open_browser=browser, port=0,
                            fetch=lambda *_a, **_kw: self.fail("Unexpected token exchange"))


class TraktPreferencesTests(unittest.TestCase):
    def test_connect_button_saves_and_notifies(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Tk display is unavailable")
        self.addCleanup(root.destroy)
        root.withdraw()
        events = []

        class Vault:
            def save(self, key, values):
                events.append((key, values))

        def auth(client, cancel):
            self.assertFalse(cancel.is_set())
            return client, "synthetic-bearer"

        notebook = ttk.Notebook(root)
        tab = add_connections_tab(notebook, Vault(), events.append, authorize=auth)
        group = next(box for box in tab.winfo_children()
                     if isinstance(box, ttk.LabelFrame) and box["text"] == "Trakt")
        entry = next(child for child in group.winfo_children() if isinstance(child, ttk.Entry))
        entry.insert(0, "dev-id")
        buttons = [button for frame in group.winfo_children() for button in frame.winfo_children()
                   if isinstance(button, ttk.Button)]
        next(button for button in buttons if button["text"] == "Connect to Trakt").invoke()
        deadline = time.monotonic() + 3
        while not events and time.monotonic() < deadline:
            root.update()
            time.sleep(0.02)
        self.assertEqual(events, [("trakt", ("dev-id", "synthetic-bearer")), "trakt"])
        self.assertEqual(entry.get(), "")


if __name__ == "__main__":
    unittest.main()
