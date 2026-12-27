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
- The native window rehearsal below is opt-in. Its automated Python tests
  verify the harness guards, not the actual window or file picker.

### Native window rehearsal (Linux)

On a supported Linux desktop with Tauri prerequisites, use a normal build
from `tauri-prototype/`. Do not use the parity-capture binary:

    pnpm tauri build --debug --no-bundle
    python3 scripts/rehearse-fresh-window.py src-tauri/target/debug/drive-catalog-prototype

Run from an interactive terminal. The harness launches the same executable
three times under one new, temporary Linux home and XDG profile. It never
accepts a catalog or media path, and it creates both files itself in its
isolated Home. Choose only
the printed **Fictional Drive** folder in the OS picker; this is profile
isolation, not a filesystem sandbox. Quit normally at the end of each phase:

1. See the empty start. Open **Add Drive…**, cancel the picker, and confirm
   the empty catalog persists. The harness checks that no database was created.
2. Choose the fixture. Confirm the two saved rows. The harness verifies the
   complete source and inventory in the new SQLite database, then moves the
   fixture so it is absent from the selected location.
3. Relaunch. Search for **Paper Moon** and **North Star** separately and verify
   each result still shows **Fictional Drive**. The harness checks that both
   the database and media bytes are unchanged.

A successful run combines the operator’s observations with independent file
checks. Record the exact commit, OS, and result. This is not Mac or Windows
proof, a screenshot comparison, or a bundled-app test.

### Automated native Linux verification

The separate `Tauri native fresh-window rehearsal` workflow uses a disposable
GitHub-hosted X11 desktop, not the parity-capture build or a real user profile.
It drives visible controls with X11 input and checks OCR text below the saved
table header, rather than accepting search-field text as evidence. For control
location, a second contrast-normalized rendering of the same screenshot
can recover a uniquely visible label missed by raw OCR; ambiguous matches
remain a failure. The actual failed CI capture is retained as an OCR regression
fixture. The GTK chooser is navigated through its visible isolated Home, then
enters the exact, unique fixture folder after its row bounds stabilize and
requires the folder breadcrumb above the file-list header before Open. The
complete spatial relationship must be legible in one OCR pass, using a separate
contrast copy if the raw frame misses the faint header. A typed
path or a visible but unselected folder row is not selection evidence. Saved
rows require the actual Drive column label aligned with each expected row,
not a matching path prefix. Both raw and contrast OCR of the same unchanged
frame are checked for forbidden titles; one full pass must prove all positives.
Cancellation still uses raw screenshot OCR. The shared
harness checks the same SQLite and media bytes and refuses a catalog produced
by cancellation. Original screenshots and logs are available in the workflow
artifact. A passing run is Linux native behavior evidence only; it does not
satisfy the separate exact-pixel gate or demonstrate macOS/Windows behavior.
