# Trakt watched-state connector

This connector displays watched history on demand. It does not import into
the catalog. See [Connections](connections.md#connect-to-trakt-in-your-browser)
for the development-app browser sign-in and manual credentials.

- Takes an explicitly supplied app client ID and OAuth access token in memory.
  Do not store tokens in SQLite, source, logs, or release assets.
- Requests paginated watched movies and watched TV progress from Trakt. Uses
  Trakt IDs, seasons, and episode numbers, not fuzzy matching by local title.
- Does not send filenames, local URLs, paths, or existing catalog entries.
  No scrobbles or updates to Trakt. No catalog writes, automatic token refresh, or scheduled history reads.
  Credentials saved from Preferences use the native OS vault.
- Uses bounded reads, rejects redirects, and returns an error instead of a
  partial snapshot when pagination, credentials, limits, or the response fail.
  Short pages still continue until Trakt returns an empty page.
- A later app integration should use opt-in OAuth, show a local match preview,
  surface missing or ambiguous matches instead of guessing, and require an
  explicit import. Local watched state needs its own model, not a metadata tag
  written to a source file. Do not clear watched flags based on missing data.

References: [Trakt OAuth](https://developer.trakt.tv/docs/authentication-oauth),
[required headers](https://developer.trakt.tv/docs/required-headers),
[pagination](https://developer.trakt.tv/docs/pagination),
and [watched endpoint changes](https://github.com/trakt/trakt-api/discussions/775).
