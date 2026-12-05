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

## Architecture

A small layered desktop application keeps responsibilities separate without adding a web server or framework:

- `drive_catalog.py`: Tkinter presentation and controller, background job coordination
- `catalog_types.py`: classification and duplicate matching rules
- `catalog_data.py`: SQLite schema and connection helpers
- `catalog_scanner.py`: file traversal and transactional scanning
- `catalog_organizer.py`: read-only move planning and explicit, no-overwrite execution
- `media_metadata.py`: FFmpeg/Pillow adapters
- `dependency_setup.py`: optional dependency checks and installation

Run the core regression tests with `python3 -m unittest -v test_catalog`.
