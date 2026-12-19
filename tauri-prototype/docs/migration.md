# Drive Catalog migration: Tk reference to Tauri

The existing Tk app is the reference and stays shipped. This branch must not
replace it until native visual comparisons show zero different pixels in each
required default state, feature behavior is verified, and the owner separately
authorizes cutover. See [the native visual gate](visual-parity.md).

## Sequence and acceptance

| Slice | Tk contract to preserve | Evidence needed before marking complete |
| --- | --- | --- |
| Window and library | Search and Ask Catalog, source/drive rail, covers and per-file list, keyboard and menus, placeholders, selected-file inspector | Matched native shell/covers; large grid, wheels/trackpad, zoom, narrowing and keyboard tests; hide/dock/resize inspector as optional states. The prototype grouped metadata list is fixture-verified only; Tk per-file columns and native list comparison remain open |
| TV grouping | One cover per show, counts based on cataloged episodes, inline expansion, season filter, episode information | Same fixture natively; across-drive counts and empty, inline, selected-episode states |
| Drive inventory | Add, labels, saved location, scan progress, refresh, offline inventory and sorting/filtering | Disposable Tk databases and mounted fixture trees; revision, rescan, migration and cancellation tests, no live drives by default |
| Library actions → Drive labels | Copy a saved label, browse its inventory, or relabel it without touching the volume | Test each action with a disconnected fixture; verify relabel preserves inventory, artwork and saved device paths, and rejects conflicting labels |
| Organized view | Browse category groups from the catalog, including offline drives | Fictional per-file view uses the same saved categories, drive labels and columns as the Tk Organized query. Local Tk query and browser fixture proof; native terminal rehearsal compares a saved-title page on a standalone backup. Native Organized GUI, full classification/filter parity, and user-selected source remain open |
| Organize files on drive | Preview exact destinations before approved moves; keep companion files together, flatten one-file folders, and skip mixed categories and music | Rehearse on a disposable mounted tree; cover stale files, collisions, no overwrite, and success/skip/failure results. Verify only successful moves update inventory and old directories are removed only when empty |
| Duplicate Review | Group by filename or normalized video title/year; keep editions and episodes distinct; show every member of a matched group | Read-only fixture view matches Tk groups across disconnected drives, retains all members under a matching filter, and shows advisory resolution only. A standalone terminal rehearsal covers saved-title matches and whole-group paging on a fictional Tk backup past 2,000 copies. No GUI backup browsing, complete Tk search, or real-catalog verification yet |
| File Info and filesystem actions | Per-file technical sources, artwork, metadata, bulk edits; copy, rename and system Trash | Read-only previews; per-file outcomes, no overwrite, stale/offline/collision refusal, rollback and confirmation; no real media in tests |
| Metadata | Manual cover and details, TVmaze show and episode scope, Wikidata-only movies | Reselection and exact-match previews; confirmed bulk save; fixture provider responses and no package defaults that share paths |
| Ask Catalog, MCP, connections | Offline search and local read-only MCP, optional provider-neutral AI; credential-store fallback | Frozen Mac/Windows process, explicit remote preview/approval, secrets neither logged nor synced |
| Sync and Trakt | Read-only snapshots keeping device roots separate; browser sign-in/read-only watched history | Disposable cross-device catalogs and callback fixtures; real provider test only separately authorized |
| Distribution | Native Mac and Windows builds, semver, platform menus and release checks | Clean platforms, bundle/version/signature evidence as applicable, tested cutover/rollback, no release before approval |

Use the [frontend architecture](https://github.com/tverderesi/arch_docs/blob/main/frontend-architecture.md)
for the React feature layers and [backend architecture](https://github.com/tverderesi/arch_docs/blob/main/backend-architecture.md)
for Rust domain, use cases, adapters, Tauri delivery, and composition. Keep
content metadata validation and signed/native boundaries separate. Use the
PStack-derived verification flow: a scoped contract, a user-entry-point test,
denied/error-case assertions, and exact CI/per-platform evidence before claiming
hardening, native parity, or performance wins. Dependency and release gates
must not be weakened to get a passing result.

## Upgrade and rollback rehearsal

The existing SQLite projection proves a small read-only query, not upgrade safety.
Before cutover, build a disposable catalog with the released Tk app. Include
per-file edits and notes, file and show artwork, an offline drive with a saved
mount, and a committed edit still in SQLite's write-ahead log. Use SQLite's
consistent backup mechanism while the fixture is open, not a raw copy of the
database file and not a Library Sync snapshot.

Open the staged copy in Tauri and compare those records and artwork with the Tk
reference. Force a staging failure before activation, then reopen the original
with Tk and verify it is intact, including the committed edit. Rehearse restoring
the backup to a fresh location and reopening it in Tk as a separate check.
Record the Tk version, schema revision, and fixture results; do not touch a
personal catalog or mark this gate complete from the existing projection test.

Performance is a separate gate: after matched visuals, compare launch, resident
memory, search latency, and scrolling on the same machine with the same
2,000-entry fixture. Do not infer a win from the eight-entry prototype.
