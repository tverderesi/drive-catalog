# Fresh inventory

Entry: the developer CLI calls the fresh catalog use case, which walks only
the explicitly selected folder and passes relative-path records into a
separate SQLite adapter. The desktop window still uses sample data.

| State | Action | Outcome |
| --- | --- | --- |
| Untracked | Scan selected disposable folder | Collect supported video metadata without writing media, then commit the source and its rows in one transaction. |
| Untracked | Root missing, scan error or bounds exceeded | Do not add a source. |
| Tracked | Try scanning the same canonical root again | Refuse; rescan and relink are separate future workflows. |
| Tracked | Search after the folder disappears | Read only the saved catalog, including matches by the drive label of an episode. |
| Any | Search via a directory alias | Resolve the parent just as for a scan, without following a linked database file or creating a missing one. |

Identity is the app-owned source ID plus the relative path. Display labels
and filesystem roots are not row identities. Blank search lists rows; title,
path and label searches match literal substrings using SQLite's ASCII
case-folding. The CLI does not export absolute source paths. The scanner only
collects video files, guesses titles from their names, skips links, and does
not open media contents. Token-delimited SxxExx is an episode hint, not provider
metadata. No automatic discovery, live media actions, network, or Tk import.

The macOS branch workflow exercises the native CLI with
`scripts/check-fresh-catalog.py`. That proves process restart and offline
read-only search, not native WebView behavior. On Unix it also checks that an
aliased parent works in separate processes, a linked database filename is
rejected, and the saved bytes remain unchanged.
