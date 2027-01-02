# Drive Catalog

Drive Catalog indexes external drives so you can find files, browse media metadata and artwork, and review likely duplicates even when the drives are unplugged.

## Screenshots

**Inventory** opens in Covers. Switch to List for the table shown below.

![Inventory showing nine sample files across the Archive and Portable drives](docs/screenshots/inventory.jpg)

**Duplicate Review** groups likely matches and highlights the higher-resolution video copy.

![Duplicate Review comparing sample movies, TV episodes, and music tracks across both drives](docs/screenshots/duplicate-review.jpg)

## Getting started

Run the app where your external drives are connected. You’ll need Python 3.10 or newer with Tkinter. Use `py drive_catalog.py` on Windows or `python3 drive_catalog.py` on macOS and Linux. Select **Add drive** and choose the drive’s root folder.
To enable saved provider keys when running from source, install the vault helper with the same Python interpreter you use to launch the app:

- macOS: `python3 -m pip install -r requirements.txt`
- Windows: `py -m pip install -r requirements.txt`

The standalone downloads already bundle the helper. Offline features and session-only AI credentials do not need it.



Use **Install media tools** to set up optional FFmpeg and Pillow support. The scan shows a percentage, count, and current path. **Organized view** groups catalog files offline; **Organize files on drive** previews non-overwriting moves of loose files and single-category folders. The library excludes music so it can be managed independently by MusicBee. See the [full setup and usage guide](README.txt).

## Media library interface

- Browse the sortable cover grid with continuous scrolling, or switch Inventory to List for the detailed table. TV episodes are grouped into one card per show; selecting a show leaves the grid in place and opens a season filter and episode list at right. Duplicate copies stay available. Use arrows and Enter in the grid, Escape to return from a show, and right-click or Shift+F10 for file actions. Resize covers with Command+/Command− (Ctrl on Windows and Linux) or Cover Size in the library menu. On macOS the View menu also provides these commands and sidebar/inspector toggles. Covers use cached artwork and work with drives unplugged. Rescan with Pillow available to cache thumbnails for cataloged pictures. Missing artwork gets a stable geometric poster generated locally. Real cached artwork always takes precedence. Movie covers show the title, known release year and director, plus the cataloged drive. Library Preferences controls the default view, sort order, and geometric covers.
- Use the library and device filters in the left sidebar, with context-specific columns (TV show, season, episode, title, duration, and more), sortable headers, and a file inspector with saved artwork.
- Open **File Info** for editable catalog metadata and a separate read-only technical table. FFprobe values and filename hints are labeled separately. With multiple files selected, choose **Media type** in **File Info** to reclassify them together, or leave it unchanged. Use the file picker in bulk File Info to inspect each selected file’s metadata, technical details, cover and overview. Bulk edits update only the catalog, not the original files.
- Select several rows or episodes using Shift or Ctrl / Command to edit shared metadata. Only checked fields change, in a single catalog transaction; original media tags are not overwritten.
- Select **Copy to folder** to copy files without moving or replacing them. **Rename file** previews a single physical rename, preserves the extension, and refuses unsafe or already-used names.
- Move a selected file to the operating system Trash / Recycle Bin after confirming its full path. Unavailable recycling or changed/offline files produce an error rather than a permanent deletion attempt.
- Physical organization previews loose files and single-category folders. Folders with multiple files move together; a folder containing exactly one file is flattened, and the source folder is removed only if empty. Existing targets and mixed/music folders are skipped. Successful moves remove the original path.

## Internet metadata lookup

Select a movie or TV episode and choose **Look up online…** in the file inspector. Edit the suggested title and year, search, select a matching result, preview its details, then save. Movie lookup does not download artwork. The tool only sends the entered title and relevant provider identifiers or filters; it never uploads a media file or the full local path. Imported tags and supported TV thumbnails are stored offline and survive rescans and organizer moves.

- **TVmaze** — free, no API token needed for TV shows, including episode names and air dates. [TVmaze API](https://www.tvmaze.com/api), [CC BY-SA data license](https://creativecommons.org/licenses/by-sa/4.0/).
- **[Wikidata](docs/wikidata-movies.md)** — movies only, with title, release date or year, directors, genres and the source item when available. No account or key; existing artwork stays.
- **TMDB** — an optional TV-only provider with genres, dates, descriptions and posters. Enter your [API Read Access Token](https://www.themoviedb.org/settings/api) in the lookup dialog; it is remembered for the current session if entered in lookup. To save it across restarts, use [Preferences → Connections](docs/connections.md) on macOS or Windows. Alternatively set `TMDB_READ_TOKEN` in your environment. This product uses the TMDB API but is not endorsed or certified by TMDB.

Lookups are opt-in. Nothing is automatically matched, overwritten, or downloaded during a scan.

## Library Sync

Pick a shared folder and publish each device's snapshot. Other computers can
browse those catalogs read-only. Local mount paths, private notes, credentials
and actual media stay on the publishing device. Read the
[Library Sync guide](docs/library-sync.md) before sharing a folder.

## Trakt

Choose **Integrations → Trakt watched history** to read watched movies and TV episodes using your own Trakt application client ID and OAuth access token. The read is explicit, requires no Drive Catalog file access, and shows the results in a separate window. Results are not persisted; credentials are saved only if you explicitly use [Preferences → Connections](docs/connections.md). This is not a local watched-state import or scrobbling integration. See the [connector notes](docs/trakt-watched-connector.md).

## Downloads / native builds

The [Build native bundles workflow](https://github.com/tverderesi/drive-catalog/actions/workflows/build-bundles.yml) builds and tests standalone apps for Apple Silicon Macs, Intel Macs and 64-bit Windows. Download the standalone bundle for your platform from [GitHub Releases](https://github.com/tverderesi/drive-catalog/releases). For untagged test builds, use the artifact from a successful workflow run. The macOS archive contains `Drive Catalog.app`; extract it before opening. The Windows GUI download is still `Drive-Catalog-Windows-x64.exe`; releases advertising packaged MCP also include an optional console-only companion. See the [MCP setup guide](docs/mcp-catalog.md) for both platforms. Python, Tk, Pillow and native Trash support are bundled; FFmpeg remains optional and can be installed through the in-app media tools button. These are unsigned development builds, not notarized or signed installers. Finder displays the numeric SemVer (e.g. `0.5.0`); the bundle’s `DriveCatalogVersion` property keeps the full preview label (e.g. `0.5.0-preview.1`). Artifact-only and local builds have no release tag unless supplied with `packaging/build.py --version`.

To build locally on macOS or Windows using Python 3.15:

```sh
python -m pip install -r packaging/requirements.txt
python packaging/build.py
```

The native package is generated under `dist/`. The build runs a startup smoke test against a temporary catalog so it does not touch a real catalog.


### Publish a new version

Main and pull requests run Linux Python/Tk and version-policy tests without native packaging.
To select a batch for the next preview, fast-forward the `release` branch to an exact, tested `main` commit:

```sh
git fetch origin
git switch release
git merge --ff-only <tested-main-commit-sha>
git push origin release
```

The branch is a release pointer, not a place for additional code changes. Its commits must come from main.
Promoting a commit does not build it immediately. GitHub checks once daily at 03:17 UTC (00:17 in Brasília).
To release sooner, open **Actions → Test and release Drive Catalog → Run workflow** on the default branch
and check **Publish the next SemVer preview from the release branch**. Without that box, manual runs build artifacts only.
Both preview paths skip packaging when there is no release-worthy commit.

Use Conventional Commit titles on main: `fix:` bumps patch, `feat:` bumps minor, and `!:`
or a `BREAKING CHANGE:` footer bumps major. The analyzer checks first-parent history since the
latest reachable release tag. Automatic versions use `vMAJOR.MINOR.PATCH-preview.1`; the build
products are not signed or notarized, and no automated release is marked latest.

To cut a manual build and release, push a new version tag from `main` history.
Use a preview suffix to make the unsigned status clear. For example:

```sh
git switch main
git pull --ff-only
git tag v0.1.1-preview.1
git push origin v0.1.1-preview.1
```

Scheduled or requested previews with new release-worthy commits, explicit version tags, and manual artifact-only runs build and smoke-test the native apps. Release runs publish the platform downloads, the MCP companion when provided by the promoted source, and `SHA256SUMS.txt` only after all builds succeed and the full asset set is verified. All releases from this workflow are previews, even when an operator supplies
a tag without the suffix. The release job refuses existing releases or drafts
instead of overwriting them. If a run fails after reserving a tag, inspect the
run's verified artifacts and any existing draft before publishing manually.
If another release tag changes while a preview is being prepared, rerun all
jobs to replan without moving tags. Pull requests, ordinary branch pushes, and manual build-only
dispatches never publish. Tag restrictions still apply; automatic releasing
uses only GitHub Actions' built-in token and does not bypass a ruleset.

## Architecture

See the [PStack verification contracts](docs/pstack.md) for reproducible catalog, file-operation, MCP and platform evidence.

A layered modular monolith separates the interface, application workflows, domain rules and platform integrations:

```text
app/
  __main__.py           # application entry point
  ui/window.py          # Tkinter presentation and controller
  application/          # workflows, service facade, background jobs
  domain/               # classification rules and immutable move commands
  infrastructure/       # SQLite repository, file operations, media adapters
  assets/               # original icon and platform icon formats
packaging/              # native bundle build scripts and dependencies
tests/                  # automated regression tests
```

`drive_catalog.py` remains a compatibility launcher; `python -m app` is also supported. The database format and location are unchanged.

Design patterns: MVC-style presentation, read-side Repository, ordered Strategy chain for file classification, coalesced progress Observer, immutable move Command, and platform Adapters. Run the tests with `python3 -m unittest discover -v`.

### Physical drive labels

When adding a drive, choose a content type to get an optional suggested label such as `SW-001` for software or `MIX-001` for mixed drives. Use the same text on the enclosure. Open **Library actions → Drive labels** to see saved locations and counts, copy a label, or browse a drive's files. Changing a label updates the local catalog and preserves its metadata; it does not rename anything on the physical drive. Music remains excluded from new scans even if you choose a music label.
