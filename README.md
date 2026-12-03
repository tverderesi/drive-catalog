# Drive Catalog

Drive Catalog indexes external drives so you can find files, browse media metadata and artwork, and review likely duplicates even when the drives are unplugged.

## Screenshots

**Inventory** shows which drive each file is on and lets you filter by file type.

![Inventory showing nine sample files across the Archive and Portable drives](docs/screenshots/inventory.jpg)

**Duplicate Review** groups likely matches and highlights the higher-resolution video copy.

![Duplicate Review comparing sample movies, TV episodes, and music tracks across both drives](docs/screenshots/duplicate-review.jpg)

## Getting started

Run the app where your external drives are connected. You’ll need Python 3.10 or newer with Tkinter. Use `py drive_catalog.py` on Windows or `python3 drive_catalog.py` on macOS and Linux. Select **Add drive** and choose the drive’s root folder.

Choose a content type for a suggested physical label, such as `MU-001` for music or `SW-001` for software. Print the same label for the drive enclosure. The **Drives** tab lets you copy labels, update them, and find the files on each drive.

FFmpeg enables media metadata and local artwork previews. Pillow adds image details such as camera make and model. See the [full setup and usage guide](README.txt).
