# Optional connection credentials

If you run from source, use the same Python interpreter as the launcher to install the native vault helper: `python3 -m pip install -r requirements.txt` on macOS, or `py -m pip install -r requirements.txt` on Windows. Standalone builds bundle it. The app does not install packages automatically. Session-only keys do not use the vault.

Open **Preferences → Connections** to save a TMDB API Read Access Token or a
Trakt client ID and OAuth access token. Saving credentials never contacts a
provider. An explicit TMDB lookup or Trakt history read can use the saved
credentials when no session-only credentials are specified.

Wikidata movie lookup, TVmaze and the whole-show episode lookup do not need an account or key.
A [TMDB token](https://developer.themoviedb.org/v4/docs/authentication-application)
is only needed for optional TMDB TV lookups. Trakt is only needed for Trakt watched history.

On macOS and Windows, the application selects the matching operating system
vault directly. It does not write keys to the catalog, local preferences JSON,
release logs, or shared Library Sync snapshots. The credentials dialog does not
reload saved values into form fields. **Forget** deletes only that provider's
saved entry on this device. Keys inherited from environment settings are not
managed by Preferences. On unsupported systems, or if the vault is unavailable,
enter credentials for the current session in the provider dialog instead.

### Connect to Trakt in your browser

1. In [Trakt My Apps](https://developer.trakt.tv/apps), edit or create a **Development** app.
2. Add `http://127.0.0.1:8769/trakt/callback` under **Redirect URIs**.
   Leave **Allowed origins** blank; the native app doesn't use browser API calls.
3. In Drive Catalog, open **Preferences → Connections**, paste only the
   **Client ID**, and choose **Connect to Trakt**. Sign in and approve access
   on Trakt's site. Return to Drive Catalog once the browser says it got a response.
4. Open **Integrations → Trakt watched history** and click **Read from Trakt**.

[Trakt permits loopback redirects in Development apps](https://developer.trakt.tv/docs/create-an-app);
this flow is not intended as a hosted production integration. The callback listens only on
IPv4 loopback during sign-in. It validates the session and uses PKCE with no client secret.
The access token is stored only in the native vault. When it expires, use **Connect to Trakt**
again; this version does not refresh automatically. **Forget Trakt** clears this device's
saved credentials; revoke access on Trakt's site if you also want to revoke the account grant.
Canceling or closing Preferences before saving leaves any previous credentials unchanged.
Nothing writes to your Trakt history or local catalog.
