# Drive Catalog verification contracts (PStack)

Follow the shared [verification-first convention](https://github.com/tverderesi/arch_docs/blob/main/verification-pstack.md).
This documents the maintained Python/Tk default branch, not the independent
Tauri rewrite. Passing these contracts does not demonstrate migration parity,
native Tauri compilation, or authorize cutover or a new release.

| User journey / entry point | State owner | Invariant / observable result | Existing proof |
| --- | --- | --- | --- |
| Add or rescan drive; browse with drive unplugged | Scanner transaction + SQLite catalog | Exclude music/system artifacts; replace one drive atomically, preserve catalog-only edits; failed/offline rescan leaves previous catalog | `tests/test_catalog.py`, `tests/test_library_features.py`, `tests/test_pstack_journey.py` real temp catalog and interrupted rescan |
| Search, grouped covers or duplicate review | Catalog repository + Tk controller | Filter saved catalog, group duplicate candidates without modifying media; bounded cover widgets and stale artwork guards | [Visual checks](visual-checks.md), `tests/test_deep_cover_scroll.py`, `tests/test_cover_scroll_screen.py` on real Tk |
| Edit metadata or reclassify | SQLite metadata override repository | Checked fields only; preserve source bytes, artwork and unrelated records; stale bulk key rolls back | `tests/test_bulk_metadata.py`, `tests/test_media_tags.py`, end-to-end journey |
| Preview physical organization, rename, copy or Trash | Immutable commands + filesystem adapters + catalog transaction | Explicit operation, safe source path, no overwrite; recheck after preview; no permanent-delete fallback; failure does not silently change catalog | `tests/test_catalog.py`, `tests/test_rename_file.py`, `tests/test_copy_files.py` and offline/reconnect journey. Native Trash/ACL/mount failure needs platform proof. |
| Optional online lookup or Trakt history | User-reviewed provider preview; local metadata store | Explicit search, only relevant entered title/provider identifiers sent, no media or local path; no automatic write; preview/save separately; credentials not in catalog | [Wikidata](wikidata-movies.md), [show episodes](show-episode-metadata.md), [connections](connections.md), [Trakt](trakt-watched-connector.md), injected fixture tests; actual providers not called |
| Publish and browse library snapshot | Local device's SQLite catalog; explicit shared folder | Read-only remote snapshots, mount paths/private notes/media/credentials stay local; partial or corrupt remote file retains last good state | [Library Sync](library-sync.md), `tests/test_catalog_sync.py`, `tests/test_catalog_sync_screen.py` with two disposable catalogs |
| Read catalog via opt-in MCP | Read-only existing SQLite connection | No actual media reads, roots, notes or write methods; saved relative paths and bounded exact results even offline | [MCP guide](mcp-catalog.md), `tests/test_mcp_catalog.py`, actual scanned/edited source catalog through stdio in `tests/test_pstack_journey.py` |
| Native package and release | Tested source commit, platform bundle and checksum manifest | Exact test catalog, unsigned dev packages labeled, no release on normal main/PR push | [Build and release steps](../README.md#downloads--native-builds), bundle-version tests, release-policy tests; platform packaging separate |

## Run the verification

From the repository root, use Python 3.10+ with Tkinter, Pillow and native
Trash support as needed. The Linux PR/default-branch workflow installs Python
Tk, Pillow 13.0.0 and Send2Trash 2.2.0, creates a virtual display and runs:

```sh
xvfb-run -a python -m unittest discover -v
# Headless cross-boundary fixture, no GUI or optional provider needed:
python -m unittest tests.test_pstack_journey -v
```

Without a display, `python -m unittest discover -v` skips Tk cases; report
skips accurately. The cross-boundary fixture creates two real temporary
directories and a temporary database, scans, manually overrides metadata,
interrupts an atomic rescan, parks a fixture drive to simulate disconnect,
checks offline copy rejection and uses the actual launcher over MCP stdio to
read the saved title without returning a mount path, notes or media. Restore
the fixture mount, rescan and confirm the same overrides and copy bytes.
No real volume, user database, credentials, media or provider requests.

Verify existing version-policy CI alongside Linux unit/Tk tests at the exact
PR and resulting main commit. The documented native packaging/release workflow
has independent gates and startup smoke on disposable data. A PR or main CI
result alone is not evidence of a packaged macOS or Windows release.

## Boundaries

A Linux Tk fixture is not a physical Mac test (media preview, trackpad, Finder,
permissions, Trash or external drives). An interrupted test rescan does not
establish every file-operation failure mode. Never use actual user catalogs,
media, provider keys or shared sync folders in automation. The Tauri branch
has its own feature contracts, native compilation, temporary fixtures and
migration decision; these Python evidence claims do not transfer to it.
