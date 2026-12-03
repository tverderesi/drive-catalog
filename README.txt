DRIVE CATALOG

Run this on the computer where your external drives are plugged in.
Extract the ZIP before running the app.

Windows
  Install Python 3.10 or newer from python.org with Tcl/Tk support.
  Open a terminal in this folder and run: py drive_catalog.py

macOS and Linux
  Open a terminal in this folder and run: python3 drive_catalog.py
  Python needs Tkinter. The python.org macOS installer includes it.
  Some Linux distributions package it separately (python3-tk on Ubuntu).

Add drive
  Choose the main content type for a suggested physical label, such as
  MU-001 for music, SW-001 for software or MIX-001 for mixed contents.
  Use the suggestion or enter your own label. Print the exact text with
  your label maker, stick it on the drive, then choose its root folder.
  Scan one drive at a time. Unplug it after the scan completes.

Drives
  The Drives tab lists physical labels, last scanned folders, dates and
  file counts. Select a drive and use Copy label for your label maker,
  or View files to filter the Inventory by that drive.
  Use Change label and then Use suggested label to pick an ID based on
  an existing drive's cataloged file types. The app suggests Mixed when
  it finds multiple recognized types. You can edit any suggestion.
  Changing a label updates your saved catalog without rescanning.

Inventory
  Search saved file paths or metadata, including artist, album and title.
  Choose All drives to search
  across your collection. Double-click a row to see the last scanned path.
  Use File type to filter movies and videos, TV shows, music, pictures,
  games, software, disc images, or other files. The app uses extensions,
  episode markers (such as S02E04), and recognizable folder names.
  For example, a .iso in a Games folder appears under Games. A .iso with
  no recognizable folder appears under Disc images. Existing catalogs
  gain these filters without rescanning.

Metadata and artwork
  Install FFmpeg and make ffprobe and ffmpeg available on your PATH.
  During a scan, the app reads available media tags, stream dimensions,
  duration and codecs. Video dimensions take precedence over filename
  resolution tags. Install Pillow (python -m pip install Pillow) to
  capture additional image details such as camera make and model.
  Double-click an entry to see its saved metadata and artwork.
  Artwork comes from embedded covers or local JPEG, PNG or WebP files.
  Use the media filename with an image extension, poster.jpg for a video
  folder, or cover.jpg or folder.jpg for a music folder. The app saves
  a small offline preview. There is no online artwork lookup.
  If a tool or metadata is unavailable, the scan still saves the
  inventory. Rescan an existing drive to collect metadata and artwork.

Duplicate review
  Other files are paired by matching filename. Videos are grouped using
  title and release year when present, with common release tags stripped.
  Common edition markers and episode identifiers help keep cuts and
  episodes apart. Use matching title/year naming for best results.
  All members of a group appear when one member matches the search/filter.
  If a group has 4K and 1080p copies, the higher-resolution copy is marked
  and the lower-resolution copy is flagged for review. Compare playback,
  cuts, audio and subtitles before
  deciding what to keep. The app never moves or deletes your files.

Rescan
  Select the saved drive label, click Rescan selected drive, and pick
  the folder again. You can select a new mount path after reconnecting.
  A completed rescan replaces that drive's previous inventory. Choose the
  same drive and folder scope. Symlinks and junctions are skipped.

Catalog storage
  The SQLite database lives in .drive-catalog/catalog.sqlite3 inside your
  home folder. To back it up, close the app before copying the database.
  The catalog contains paths, file sizes, match details, media metadata
  and artwork previews.
