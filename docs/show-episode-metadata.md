# Fetch metadata for all episodes

From a show's episode panel, choose **Fetch metadata for all episodes**.
Search by title, explicitly pick the correct TVmaze result, and preview
matches across the entire catalog. This includes offline drives and ignores the
current drive and season filters. Only the title you enter and selected
TVmaze show ID are sent; no local paths or file contents are transmitted.

Files match only when the season and episode number are known and TVmaze has
one corresponding entry. Duplicate local copies are reviewed separately.
Unnumbered or multi-episode files, duplicate provider entries and episodes
without an exact match are skipped. TVmaze's airing order is used, not DVD order.
Select a preview row to inspect the provider values before saving.

Saving replaces only the listed catalog fields (title, air date, synopsis and
attribution when supplied). No file bytes, existing artwork, show name or
episode numbers change. If an episode was added, removed or edited since the
preview, redo the preview. An error rolls back all writes in the batch.

Metadata is from [TVmaze](https://www.tvmaze.com/api) under CC BY-SA.
