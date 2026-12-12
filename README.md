# Drive Catalog

Drive Catalog indexes external drives so you can find files, browse media metadata and artwork, and review likely duplicates even when the drives are unplugged.

## Screenshots

**Inventory** opens in Covers. Switch to List for the table shown below.

![Inventory showing nine sample files across the Archive and Portable drives](docs/screenshots/inventory.jpg)

**Duplicate Review** groups likely matches and highlights the higher-resolution video copy.

![Duplicate Review comparing sample movies, TV episodes, and music tracks across both drives](docs/screenshots/duplicate-review.jpg)

## Getting started

Run the app where your external drives are connected. You’ll need Python 3.10 or newer with Tkinter. Use `py drive_catalog.py` on Windows or `python3 drive_catalog.py` on macOS and Linux. Select **Add drive** and choose the drive’s root folder.

Use **Install media tools** to set up optional FFmpeg and Pillow support. The scan shows a percentage, count, and current path. **Organized view** groups catalog files offline; **Organize files on drive** previews non-overwriting moves of loose files and single-category folders. The library excludes music so it can be managed independently by MusicBee. See the [full setup and usage guide](README.txt).

## Media library interface

- Browse the sortable cover grid, or switch Inventory to List for the detailed table. Covers use cached artwork and work with drives unplugged. Rescan with Pillow available to cache thumbnails for cataloged pictures. Missing artwork gets a placeholder.
- Use the library and device filters in the left sidebar, with context-specific columns (TV show, season, episode, title, duration, and more), sortable headers, and a file inspector with saved artwork.
- Edit catalog metadata and category from the file inspector. Corrections persist across rescans and organizer moves; original media tags are not overwritten.
- Move a selected file to the operating system Trash / Recycle Bin after confirming its full path. Unavailable recycling or changed/offline files produce an error rather than a permanent deletion attempt.
- Physical organization previews loose files and single-category folders. Folders with multiple files move together; a folder containing exactly one file is flattened, and the source folder is removed only if empty. Existing targets and mixed/music folders are skipped. Successful moves remove the original path.

## Internet metadata lookup

Select a movie or TV episode and choose **Look up online…** in the file inspector. Edit the suggested title and year, search, select a matching result, preview its details and poster, then save. The tool sends only the search title and optional year/season/episode values to the selected service; it never uploads a media file or the full local path. Imported tags and poster thumbnails are stored offline and survive rescans and organizer moves.

- **TVmaze** — free, no API token needed for TV shows, including episode names and air dates. [TVmaze API](https://www.tvmaze.com/api), [CC BY-SA data license](https://creativecommons.org/licenses/by-sa/4.0/).
- **TMDB** — movies and TV shows, with genres, release dates, descriptions, and posters. Enter your [API Read Access Token](https://www.themoviedb.org/settings/api) in the lookup dialog; it is remembered for the current session only. Alternatively set `TMDB_READ_TOKEN` in your environment. This product uses the TMDB API but is not endorsed or certified by TMDB.

Lookups are opt-in. Nothing is automatically matched, overwritten, or downloaded during a scan.

## Downloads / native builds

The [Build native bundles workflow](https://github.com/tverderesi/drive-catalog/actions/workflows/build-bundles.yml) builds and tests standalone apps for Apple Silicon Macs, Intel Macs and 64-bit Windows. Download the standalone bundle for your platform from [GitHub Releases](https://github.com/tverderesi/drive-catalog/releases). For untagged test builds, use the artifact from a successful workflow run. The macOS archive contains `Drive Catalog.app`; extract it before opening. The Windows artifact contains `Drive-Catalog-Windows-x64.exe`. Python, Tk, Pillow and native Trash support are bundled; FFmpeg remains optional and can be installed through the in-app media tools button. These are unsigned development builds, not notarized or signed installers.

To build locally on macOS or Windows using Python 3.15:

```sh
python -m pip install -r packaging/requirements.txt
python packaging/build.py
```

The native package is generated under `dist/`. The build runs a startup smoke test against a temporary catalog so it does not touch a real catalog.


### Publish a new version

After merging the desired changes to `main`, push a new version tag from that history. Use `vMAJOR.MINOR.PATCH` for a stable release or a suffix such as `-preview.1` for a prerelease. For example:

```sh
git switch main
git pull --ff-only
git tag v0.1.1
git push origin v0.1.1
```

GitHub Actions runs the same native tests and smoke builds as a pull request. It publishes the three direct downloads and `SHA256SUMS.txt` only after all builds succeed and the full asset set is verified. Prereleases are not marked latest. The release job refuses existing releases or drafts instead of overwriting them. If publishing fails after draft creation, inspect the draft and complete it manually only after verifying its assets, or use a new tag. Builds from branches and pull requests never publish. A maintainer can restrict creation of `v*` tags to authorized release managers in the repository’s rulesets.

## Architecture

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
