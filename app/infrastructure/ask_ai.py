"""Optional, generic OpenAI-compatible translation. Never accesses the catalog."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import ssl
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener

from app.domain.ask_catalog import clean_question, model_question

PRESETS = {
    "Gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "Ollama (local)": "http://127.0.0.1:11434/v1",
    "OpenAI": "https://api.openai.com/v1",
}
MAX_RESPONSE = 65_536
SYSTEM = (
    'Translate the user question into JSON with exactly two string keys, "kind" and "query". '
    'For listing cataloged drives use {"kind":"drives","query":""}. '
    'Otherwise use {"kind":"search","query":"literal search term"} with only the title/file term. '
    'Never answer the question or invent a location. Return JSON and nothing else.'
)


@dataclass(frozen=True)
class AIProfile:
    endpoint: str
    model: str

    @property
    def credential_slot(self):
        return "ask-ai-" + sha256(self.endpoint.encode("ascii")).hexdigest()


def profile(endpoint, model):
    endpoint, model = endpoint.strip(), model.strip()
    try:
        parsed = urlsplit(endpoint)
        host = parsed.hostname
        port = parsed.port
    except ValueError:
        raise ValueError("Enter a valid OpenAI-compatible API URL.") from None
    if (not endpoint.isascii() or any(ord(c) <= 32 or ord(c) >= 127 for c in endpoint)
            or "\\" in endpoint or not host or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or len(endpoint) > 350
            or parsed.scheme not in {"http", "https"}
            or (parsed.scheme == "http" and host not in {"127.0.0.1", "::1", "localhost"})
            or (port is not None and port == 0)):
        raise ValueError("Use HTTPS, or HTTP on localhost for a local model. Omit credentials and URL parameters.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}", model):
        raise ValueError("Enter the model ID supplied by your provider.")
    normalized = endpoint.rstrip("/")
    if not normalized.endswith("/chat/completions"):
        normalized += "/chat/completions"
    return AIProfile(normalized, model)


def read_profile(path):
    try:
        with path.open(encoding="utf-8") as stream:
            data = json.loads(stream.read(2049))
        return profile(data["endpoint"], data["model"])
    except (OSError, KeyError, AttributeError, TypeError, ValueError, RecursionError):
        return None


def save_profile(path, config):
    temp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=Path(path).parent, delete=False) as stream:
            temp = Path(stream.name)
            json.dump({"endpoint": config.endpoint, "model": config.model}, stream)
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_):
        raise OSError("The AI endpoint redirected. Configure its final URL directly.")


def _complete(config, question, token):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        if not isinstance(token, str) or not token.isascii() or any(not 33 <= ord(c) <= 126 for c in token):
            raise ValueError("The AI key is not valid. Update it in settings.")
        headers["Authorization"] = "Bearer " + token
    data = json.dumps({
        "model": config.model,
        "stream": False,
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}],
    }).encode("utf-8")
    try:
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        context = ssl.create_default_context()
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=context), NoRedirect())
    try:
        with opener.open(Request(config.endpoint, data=data, headers=headers, method="POST"), timeout=18) as response:
            body = response.read(MAX_RESPONSE + 1)
        if len(body) > MAX_RESPONSE:
            raise ValueError("The AI response was too large. Use local search or another model.")
        try:
            payload = json.loads(body)
            return payload["choices"][0]["message"]["content"]
        except (ValueError, TypeError, KeyError, IndexError, RecursionError):
            raise ValueError("The AI endpoint did not return a supported chat response.") from None
    except HTTPError as err:
        raise OSError(f"The AI endpoint returned HTTP {err.code}. Check its URL, key, or model.") from None
    except (URLError, TimeoutError):
        raise OSError("Could not reach the AI endpoint. Local search is still available.") from None


def translate(config, question, token=""):
    verified = profile(config.endpoint, config.model)
    return model_question(_complete(verified, clean_question(question), token))
