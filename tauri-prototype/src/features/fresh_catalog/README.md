# Fresh desktop catalog

A normal Tauri window starts here. It browses a flat, read-only index of saved
filenames; it is not grouped TV, cover art, rescan, or metadata editing. The
existing dev browser sample and native screenshot harness retain the old
fictional gallery. Nothing imports, updates, or deletes a Tk database.

| Event | State owner | Result |
| --- | --- | --- |
| Open or restart | Query hook and native read port | A missing database shows an empty start; an unreadable or incompatible database reports an error. No directories or databases are made by a read. |
| Add Drive, then dismiss picker | Rust delivery | No folder selected, no scan, no new catalog; current results stay intact. |
| Add Drive, then choose one folder | Rust delivery and fresh catalog service | One picker/scan at a time; use the path selected by the OS, not a WebView argument. The new source and videos commit in one transaction; the UI refreshes and reports the saved count. |
| Read, search or page | Hook and validated service | Read at most 50 rows from app-private SQLite. Search title, drive label, or relative path; never reopen or probe a source to display saved rows. |
| Failed or duplicate scan | Rust storage; UI announces error | Do not replace saved rows or silently retry a scan. Native enumeration runs off the WebView thread. |

On supported desktop platforms the OS picks a directory through the
[Tauri dialog plugin](https://v2.tauri.app/plugin/dialog/). Browser code can
ask for a picker but cannot pick a path, choose a database, or resolve media.
The query is submitted on Enter or Search. The UI validates native replies
with Zod; relative paths and stable source IDs are display/lookup data, never
write paths. UI strings are available in the existing locale catalogs.
The current SQLite match inherits the existing ASCII case folding.

## Verification

- Rust's desktop catalog test checks empty initialization, duplicate refusal,
  offline search, and unchanged fictional media, SQLite and legacy bytes.
- Chromium with a mocked Tauri IPC boundary tests the actual entry route,
  cancelled pick, scan completion, duplicate error, reload and search.
- Actual window proof still requires a Mac or Windows (or supported Linux)
  WebView and the real file picker: select a disposable folder with samples,
  close the app, move that folder away, relaunch, and search for the saved
  records. Do this only with fixture media and an isolated app profile. Then
  confirm its files and unrelated catalogs were unchanged. The mock is not
  proof of a native window or bundled app.
