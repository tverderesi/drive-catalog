# Fresh inventory

Entry: the desktop Add Drive and developer CLI call the fresh catalog use
case, which walks only an explicitly selected folder and passes relative-path
records into a separate SQLite adapter. Rescan is currently developer CLI
and application-layer only; the normal desktop does not expose it yet.

| State | Action | Outcome |
| --- | --- | --- |
| Untracked | Scan selected disposable folder | Collect supported video metadata without writing media, then commit the source and its rows in one transaction. |
| Untracked | Root missing, scan error or bounds exceeded | Do not add a source. |
| Tracked | Try scanning the same canonical root again | Refuse; rescan uses the saved source ID, not a new folder or label. |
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

## Rescan contract

Developer entry: `--rescan-fresh-catalog DATABASE SOURCE_ID`.
The application owns capture of the prior inventory, enumeration and the
cancellation boundary. The persistence adapter owns the immediate transaction
and compare-and-swap check; the media adapter only stages discovered records.
The current CLI runs to completion; the cancellation callback is available to
future interactive delivery, not a CLI flag or a desktop button.

| State | Event / guard | Outcome / effect |
| --- | --- | --- |
| Saved | Rescan an existing positive source ID, unchanged canonical root | Stage videos without altering saved rows or media. |
| Saved | Unknown ID, missing or redirected root | Fail with source_not_found / source_unavailable; retain prior inventory. |
| Staging | Traversal fails, bounds exceeded, or cancellation observed | Discard staged records, retain the prior committed inventory. |
| Staging | Completed scan, saved snapshot unchanged | Replace just that source's rows atomically; preserve its ID, label and root. |
| Committing | Other writer changed prior snapshot | source_changed; no stale replacement. |
| Committing | Cancellation before commit | Roll back even if old rows were deleted within the transaction. |
| Committed | Complete empty scan | Save zero rows for the existing source; the source remains registered. |
| Committed | Cancellation after commit begins | No rollback promise; a successful commit is final. |

A scan is not a filesystem snapshot: changes during traversal can still affect
results, and a different physical device mounted at an identical canonical
path cannot yet be detected. Automatic relinking/device identity remains out
of scope. No implicit drive discovery, file moves, deletes, or writes. The
database path is checked outside the source, and an absent database during
rescan is never created. Saved rows are compared inside the write transaction
to avoid overwriting a changed snapshot without holding a write lock while
walking the filesystem. Only an existing, valid app-owned catalog can be
refreshed.

Verification: `rescan.rs` tests cancellation after discovering a new video,
rollback after replacement has begun, concurrent changed snapshot refusal,
missing versus empty root, redirected root, and unchanged synthetic bytes.
`scripts/check-fresh-catalog.py` drives separate CLI processes to confirm
unavailable-root refusal, replacement, unaffected second source, and successful
empty rescan followed by offline browse. Desktop source enumeration, progress
and user cancellation remain a later UI slice, and macOS/Windows GUI proof
remains open.
