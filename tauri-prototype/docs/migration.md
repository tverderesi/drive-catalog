# Drive Catalog migration: Tk reference to Tauri

The existing Tk app is the reference and stays shipped. This branch must not
replace it until native visual comparisons show zero different pixels in each
required default state, feature behavior is verified, and the owner separately
authorizes cutover. See [the native visual gate](visual-parity.md).

## Sequence and acceptance

| Slice | Tk contract to preserve | Evidence needed before marking complete |
| --- | --- | --- |
| Window and library | Search and Ask Catalog, source/drive rail, covers and list, keyboard and menus, placeholders, selected-file inspector | Matched native shell/covers; large grid, wheels/trackpad, zoom, narrowing and keyboard tests; hide/dock/resize inspector as optional states |
| TV grouping | One cover per show, counts based on cataloged episodes, inline expansion, season filter, episode information | Same fixture natively; across-drive counts and empty, inline, selected-episode states |
| Drive inventory | Add, labels, saved location, scan progress, refresh, offline inventory and sorting/filtering | Disposable Tk databases and mounted fixture trees; revision, rescan, migration and cancellation tests, no live drives by default |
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

Performance is a separate gate: after matched visuals, compare launch, resident
memory, search latency, and scrolling on the same machine with the same
2,000-entry fixture. Do not infer a win from the eight-entry prototype.
