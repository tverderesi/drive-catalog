"""Store provider credentials in an explicitly selected native OS vault."""

import json
import re
import sys

FIELDS = {"tmdb": 1, "trakt": 2}
ACCOUNT = "drive-catalog"
NAMESPACE = "com.tverderesi.drivecatalog"


class CredentialStoreError(RuntimeError):
    pass


def native_backend():
    # Never select a user-configured or third-party keyring backend.
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring

        return Keyring()
    if sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring

        backend = WinVaultKeyring()
        backend.persist = "local machine"
        return backend
    return None


class ConnectionCredentials:
    def __init__(self, backend_provider=native_backend):
        self._backend_provider = backend_provider
        self._session = {}

    def _backend(self):
        try:
            backend = self._backend_provider()
            if backend is not None:
                return backend
        except Exception:
            pass
        raise CredentialStoreError("The system credential store is unavailable. You can enter keys for this session instead.")

    @staticmethod
    def _slots(provider):
        if provider in FIELDS:
            return FIELDS[provider]
        if isinstance(provider, str) and re.fullmatch(r"ask-ai-[0-9a-f]{64}", provider):
            return 1
        raise ValueError("Unknown provider.")

    @classmethod
    def _target(cls, provider):
        cls._slots(provider)
        return f"{NAMESPACE}.{provider}"

    @classmethod
    def _validated(cls, provider, values):
        values = tuple(value.strip() for value in values)
        if len(values) != cls._slots(provider) or any(not value or not value.isascii() or
                                                  any(not 33 <= ord(ch) <= 126 for ch in value)
                                                  for value in values):
            raise ValueError("Fill in all fields with valid credential text.")
        return values

    def save_for_session(self, provider, values):
        self._session[self._target(provider)] = self._validated(provider, values)

    def clear_session(self, provider):
        return self._session.pop(self._target(provider), None) is not None

    def read_effective(self, provider):
        return self._session.get(self._target(provider)) or self.read(provider)

    def save(self, provider, values):
        target = self._target(provider)
        payload = json.dumps(self._validated(provider, values), separators=(",", ":"))
        if len(payload.encode("utf-16-le")) > 2400:
            raise ValueError("The credentials are too long for the system credential store.")
        backend = self._backend()
        try:
            backend.set_password(target, ACCOUNT, payload)
            self.clear_session(provider)
        except Exception:
            raise CredentialStoreError("Could not save to the system credential store.") from None

    def read(self, provider):
        target = self._target(provider)
        backend = self._backend()
        try:
            value = backend.get_password(target, ACCOUNT)
            if value is None:
                return None
            data = json.loads(value)
            if not isinstance(data, list) or len(data) != self._slots(provider) or not all(isinstance(v, str) and v for v in data):
                raise ValueError("Invalid vault record.")
            return tuple(data)
        except Exception:
            raise CredentialStoreError("Could not read credentials from the system credential store.") from None

    def forget(self, provider):
        target = self._target(provider)
        backend = self._backend()
        try:
            if backend.get_password(target, ACCOUNT) is not None:
                backend.delete_password(target, ACCOUNT)
        except Exception:
            raise CredentialStoreError("Could not remove the saved credentials.") from None
