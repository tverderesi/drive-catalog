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
- The build has one developer-only terminal entry point:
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
