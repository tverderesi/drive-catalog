# Rust catalog boundary

Read this before wiring a real database or adding native commands.

- The catalog module owns the read model and embedded, fictional data for this slice.
  Episode records include coordinates, title, drive display label and technical fields.
  They never expose a path, mounted root, credential, or file contents.
- The delivery module owns the Tauri command. It has no connection setup or SQL.
  It returns a stable fixture payload or a safe error; the UI service validates it.
- The backup application port reads a bounded list or title search from an explicitly
  selected standalone Tk backup. It never discovers paths. The SQLite adapter uses
  read-only and query-only settings and rejects WAL-mode inputs; the legacy live
  database is not a supported input.
- The build has developer-only terminal entry points.
  `--inspect-tk-organized-backup PATH OFFSET LIMIT TITLE` compares a bounded
  saved-title page for explicitly tagged categories on a standalone backup.
  It requires a nonempty ASCII title filter, returns relative paths and four
  display columns, and does not claim Tk’s inferred classification, hidden-entry
  filtering, general text search, Unicode matching, or any GUI behavior.
  The older summary command is:
  `drive-catalog-prototype --inspect-tk-backup PATH [OFFSET LIMIT [TITLE]]`.
  It prints drive/bytes/title JSON (no roots, paths, artwork, or notes).
  Launching normally still opens the unchanged sample catalog. No WebView command
  can open a backup. This is not a migration, GUI browse mode, or rollback claim.
- To reproduce, call `python3 scripts/create-sqlite-compat-fixture.py SOURCE BACKUP`
  with two new sibling paths under a disposable directory. The fixture uses SQLite
  backup, not a raw copy, and puts the destination in standalone journal mode.

Verification: run the Rust fixture tests, including the schema and byte-preservation
tests documented in the prototype README. Run the browser flow for selecting an
episode and comparing its details. Successful Rust compile is not a native visual test.

For the Organized read rehearsal, run
`python3 scripts/check-organized-backup.py path/to/drive-catalog-prototype`
from the prototype folder. It generates both databases with the Tk schema,
writes tags via the Tk repository, and checks two one-row pages found by a
saved title on an absent drive. Both database hashes must remain unchanged.

## Duplicate Review backup rehearsal

`--inspect-tk-duplicate-backup PATH GROUP_OFFSET GROUP_LIMIT TITLE DRIVE CATEGORY`
accepts an explicitly selected standalone Tk backup. Pass empty strings for
unused filters. Title is ASCII case-insensitive and matches only the saved
Title; category matches an explicitly saved category. Drive matches the exact
saved drive label. All supplied filters must match the **same** copy. This is
a deliberate subset of Tk search; no filename, Unicode folding, inferred
classification or hidden-entry rules are claimed.

| Entry or outcome | Owner | Invariant |
| --- | --- | --- |
| Malformed arguments, missing path, or WAL input | CLI / SQLite adapter | Fail with exit 2 and no JSON. Open only the selected standalone backup; no disk discovery. |
| Request a group page | Catalog port / SQLite adapter | Qualify before paging. Order by the stored duplicate key and offset by groups, not rows. |
| Return the page | SQLite adapter / CLI | Return up to 25 eligible groups and up to 50 eligible copies per group. `hasMore` means more groups. For an oversized group, `complete: false` and `totalCopies` distinguish omitted copies from complete groups. |
| Match a single offline copy | SQLite adapter | Return its group independently of the drive being mounted. Copies are ordered with highest saved resolution first, not as a deletion recommendation. |

Only valid relative catalog paths, drive labels, sizes, stored duplicate keys,
resolutions and quality scores are projected; raw metadata, roots and artwork
are excluded. No Tk or WebView code opens this input, and no files or catalog
rows can be moved, deleted or written through this command.

Run `python3 scripts/check-duplicate-backup.py path/to/drive-catalog-prototype`
from the prototype directory. The script uses two fictional absent drives and
a target pair after 1,000 earlier pairs. It compares the metadata-only filtered
result with Tk, checks cross-copy filters don't match, rehearses paging at the
boundary and checks the explicit oversized-group flag. Both database files
must retain identical bytes and no sidecars.
