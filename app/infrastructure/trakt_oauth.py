"""Trakt development-app OAuth over a temporary IPv4 loopback callback."""

from base64 import urlsafe_b64encode
from hashlib import sha256
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
import secrets
from time import monotonic
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request
from webbrowser import open_new_tab

from app.infrastructure.trakt import TraktError, _fetch

_HOST = "https://auth.trakt.tv"
_ADDRESS = "127.0.0.1"
_PORT = 8769
_PATH = "/trakt/callback"
REDIRECT_URI = f"http://{_ADDRESS}:{_PORT}{_PATH}"
_CLIENT = re.compile(r"[A-Za-z0-9._~-]{1,256}")
_VALUE = re.compile(r"[A-Za-z0-9._~+/=-]{1,512}")


class TraktCancelled(TraktError):
    pass


class _CallbackServer(HTTPServer):
    timeout = 0.2

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(1)
        return connection, address

    def handle_error(self, request, client_address):
        # No callback URL or query is logged.
        return


class _Callback(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        return

    def reply(self, status, message):
        data = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        try:
            parsed = urlsplit(self.path)
            values = parse_qs(parsed.query, max_num_fields=12)
        except ValueError:
            self.reply(400, "Invalid request.")
            return
        if (self.headers.get_all("Host") != [f"{_ADDRESS}:{self.server.server_port}"]
                or parsed.scheme or parsed.netloc or parsed.path != _PATH):
            self.reply(404, "Not found.")
            return
        state = values.get("state", [])
        if (len(state) != 1 or not state[0].isascii()
                or not compare_digest(state[0], self.server.oauth_state)):
            self.reply(400, "This request does not match the sign-in session.")
            return
        if "error" in values:
            self.server.denied = True
            self.reply(400, "Sign-in did not complete. Return to Drive Catalog.")
            return
        codes = values.get("code", [])
        if len(codes) != 1 or not _VALUE.fullmatch(codes[0]):
            self.reply(400, "Invalid authorization response.")
            return
        self.server.code = codes[0]
        self.reply(200, "Response received. Return to Drive Catalog to finish connecting.")


def authorize_trakt(client, cancel, *, open_browser=open_new_tab, fetch=_fetch,
                    port=_PORT, wait_seconds=150):
    if not _CLIENT.fullmatch(client):
        raise TraktError("Enter the Client ID from your Trakt development app.")
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = urlsafe_b64encode(sha256(verifier.encode("ascii")).digest()).decode().rstrip("=")
    try:
        server = _CallbackServer((_ADDRESS, port), _Callback)
    except OSError:
        raise TraktError(f"Trakt sign-in needs local port {port}. Close the app using it and retry.") from None
    with server:
        redirect = f"http://{_ADDRESS}:{server.server_port}{_PATH}"
        server.oauth_state, server.code, server.denied = state, None, False
        query = urlencode(dict(response_type="code", client_id=client, redirect_uri=redirect,
                               state=state, code_challenge=challenge, code_challenge_method="S256"))
        if cancel.is_set():
            raise TraktCancelled("Trakt sign-in canceled.")
        if not open_browser(f"{_HOST}/oauth/authorize?{query}"):
            raise TraktError("Could not open your web browser.")
        deadline = monotonic() + wait_seconds
        while not (server.code or server.denied or cancel.is_set()) and monotonic() < deadline:
            server.handle_request()
        if cancel.is_set():
            raise TraktCancelled("Trakt sign-in canceled.")
        if server.denied:
            raise TraktError("Trakt access was not approved.")
        if server.code is None:
            raise TraktError("Trakt sign-in timed out. Check the redirect URI in your Trakt app.")
        code = server.code

    body = json.dumps(dict(grant_type="authorization_code", client_id=client, code=code,
                           redirect_uri=redirect, code_verifier=verifier)).encode()
    request = Request(f"{_HOST}/oauth/token", data=body,
                      headers={"Content-Type": "application/json", "Accept": "application/json"}, method="POST")
    try:
        raw = fetch(request, timeout=12, max_bytes=16384)
        token = json.loads(raw).get("access_token") if len(raw) <= 16384 else None
        if not isinstance(token, str) or not _VALUE.fullmatch(token):
            raise ValueError
    except (AttributeError, OSError, ValueError):
        raise TraktError("Trakt could not finish sign-in. Check the Client ID and redirect URI, then retry.") from None
    if cancel.is_set():
        raise TraktCancelled("Trakt sign-in canceled.")
    return client, token
