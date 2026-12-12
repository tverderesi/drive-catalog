DRIVE CATALOG

Run this on the computer where your external drives are plugged in.
Extract the ZIP before running the app.

Windows
  Install Python 3.10 or newer from python.org with Tcl/Tk support.
  Open a terminal in this folder and run: py drive_catalog.py

macOS and Linux
  Open a terminal in this folder and run: python3 drive_catalog.py
  Python needs Tkinter. The python.org macOS installer includes it.
  Alternatively download the native macOS app or Windows executable
  from the Build native bundles GitHub workflow. The bundles include
  Python, Tkinter, Pillow and native Trash support. FFmpeg is optional.
  Some Linux distributions package it separately (python3-tk on Ubuntu).

Add drive
  Give the drive a label you can recognize, then choose its root folder.
  Scan one drive at a time. The status area displays the current file,
  progress percentage, and the number of files processed. The app counts
  files before scanning; the estimate may change if the drive changes. Unplug it after the scan completes.

Inventory
  Search saved file paths or metadata, including artist, album and title.
  Choose All drives to search
  across your collection. Double-click a row to see the last scanned path.
  Use the library sidebar to filter movies and videos, TV shows, pictures,
  games, software, disc images, or other files. Music files and named
  Music/MusicBee folders are ignored during scanning. The app uses extensions,
  episode markers (such as S02E04), and recognizable folder names.
  For example, a .iso in a Games folder appears under Games. A .iso with
  no recognizable folder appears under Disc images. Existing catalogs
  gain these filters without rescanning.

Metadata and artwork
  Drive Catalog checks for FFmpeg and Pillow on startup. Click Install
  media tools to install missing dependencies (FFmpeg via Homebrew on
  macOS or WinGet on Windows, Pillow via Python pip for source runs).
  Pillow is included in native bundles. If Homebrew is unavailable, install
  FFmpeg through your system package manager and make ffprobe and ffmpeg
  available on PATH. The catalog still works without either tool.
  During a scan, the app reads available media tags, stream dimensions,
  duration and codecs. Video dimensions take precedence over filename
  resolution tags. Pillow captures additional image details such as
  camera make and model.
  Select an entry to see its saved metadata and artwork in the file
  inspector. Category-specific columns show TV show, season, episode,
  and other useful fields. Click a column heading to sort. Use Edit
  metadata to save catalog-only corrections that survive rescans and
  organization. Use Move to Trash to remove a selected file after
  confirming its full path; the app will not permanently delete it.
  Artwork comes from embedded covers or local JPEG, PNG or WebP files.
  Use the media filename with an image extension, poster.jpg for a video
  folder, or cover.jpg or folder.jpg for a music folder. The app saves
  a small offline preview. Use Look up online to fetch poster artwork from a search result.
  If a tool or metadata is unavailable, the scan still saves the
  inventory. Rescan an existing drive to collect metadata and artwork.

Internet metadata lookup
  Select a movie or TV episode and use Look up online in the inspector.
  Search an editable title and optional year, select a match, preview its
  metadata and poster, then save. TVmaze supports TV shows without a token.
  TMDB supports movies and TV shows with a user-provided read access token
  (https://www.themoviedb.org/settings/api). The token stays in memory for
  the current session. Tags and poster thumbnails are cached offline and
  survive rescans. Only search parameters are sent, never the original file
  or its full drive path. No automatic online queries occur during scans.

Auto-organize
  Organized view groups catalog entries by category and works offline.
  Select one connected drive and click Organize files on drive. Review
  the proposed destinations and approve the moves. Recognized loose files
  and single-category folders are organized. A folder containing exactly
  one file is flattened; the old folder is removed only if empty. Folders
  containing multiple files move together, retaining companions. Mixed
  categories, music, changed files and destination collisions are skipped.
  The catalog updates after each successful move, and the original path
  is removed by the move. No existing destination is overwritten.
  A results screen lists successful, skipped and failed operations.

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
  macOS volume service folders (Spotlight, Trash, filesystem events,
  temporary items and document revisions) at the selected root are skipped.
  Other access errors still preserve the previous catalog.

Catalog storage
  The SQLite database lives in .drive-catalog/catalog.sqlite3 inside your
  home folder. To back it up, close the app before copying the database.
  The catalog contains paths, file sizes, match details, media metadata
  and artwork previews.

Physical drive labels
  Use Library actions -> Drive labels to copy a saved label, browse that
  drive, or change its label without changing anything on the physical drive.
  Mixed drives can use MIX-001, software SW-001, and so on.
