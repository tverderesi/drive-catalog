# Optional connection credentials

If you run from source, use the same Python interpreter as the launcher to install the native vault helper: `python3 -m pip install -r requirements.txt` on macOS, or `py -m pip install -r requirements.txt` on Windows. Standalone builds bundle it. The app does not install packages automatically. Session-only keys do not use the vault.

Open **Preferences → Connections** to save a TMDB API Read Access Token or a
Trakt client ID and OAuth access token. Saving credentials never contacts a
provider. An explicit TMDB lookup or Trakt history read can use the saved
credentials when no session-only credentials are specified.

TVmaze and the whole-show episode lookup do not need an account or key.
A [TMDB token](https://developer.themoviedb.org/v4/docs/authentication-application)
is only needed for TMDB. Trakt is only needed for Trakt watched history.

On macOS and Windows, the application selects the matching operating system
vault directly. It does not write keys to the catalog, local preferences JSON,
release logs, or shared Library Sync snapshots. The credentials dialog does not
reload saved values into form fields. **Forget** deletes only that provider's
saved entry on this device. Keys inherited from environment settings are not
managed by Preferences. On unsupported systems, or if the vault is unavailable,
enter credentials for the current session in the provider dialog instead.
