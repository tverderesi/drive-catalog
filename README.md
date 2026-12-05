# Drive Catalog

Drive Catalog indexes external drives so you can find files, browse media metadata and artwork, and review likely duplicates even when the drives are unplugged.

## Screenshots

**Inventory** shows which drive each file is on and lets you filter by file type.

![Inventory showing nine sample files across the Archive and Portable drives](docs/screenshots/inventory.jpg)

**Duplicate Review** groups likely matches and highlights the higher-resolution video copy.

![Duplicate Review comparing sample movies, TV episodes, and music tracks across both drives](docs/screenshots/duplicate-review.jpg)

## Getting started

Run the app where your external drives are connected. You’ll need Python 3.10 or newer with Tkinter. Use `py drive_catalog.py` on Windows or `python3 drive_catalog.py` on macOS and Linux. Select **Add drive** and choose the drive’s root folder.

Use **Install media tools** to set up optional FFmpeg and Pillow support. The scan shows a percentage, count, and current path. **Organized view** groups catalog files offline; **Organize files on drive** previews optional non-overwriting moves of loose files. See the [full setup and usage guide](README.txt).

## Downloads / native builds

The [Build native bundles workflow](https://github.com/tverderesi/drive-catalog/actions/workflows/build-bundles.yml) builds and tests standalone apps for Apple Silicon Macs, Intel Macs and 64-bit Windows. Download the artifact for your operating system from a successful workflow run. The macOS archive contains `Drive Catalog.app`; extract it before opening. The Windows artifact contains `Drive-Catalog-Windows-x64.exe`. Python, Tk and Pillow are bundled; FFmpeg remains optional and can be installed through the in-app media tools button. These are unsigned development builds, not notarized or signed installers.

To build locally on macOS or Windows using Python 3.15:

```sh
python -m pip install -r packaging/requirements.txt
python packaging/build.py
```

The native package is generated under `dist/`. The build runs a startup smoke test against a temporary catalog so it does not touch a real catalog.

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
