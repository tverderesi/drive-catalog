# Trakt watched-state connector

This is the read adapter for a future, user-initiated watched-state import. It
is not an app setting, successful OAuth connection, or catalog import yet.

- Takes an explicitly supplied app client ID and OAuth access token in memory.
  Do not store tokens in SQLite, source, logs, or release assets.
- Requests paginated watched movies and watched TV progress from Trakt. Uses
  Trakt IDs, seasons, and episode numbers, not fuzzy matching by local title.
- Does not send filenames, local URLs, paths, or existing catalog entries.
  No scrobbles or updates to Trakt. No catalog writes, token refresh, scheduled
  polling, or credential persistence.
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
