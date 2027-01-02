# Drive Catalog agent guide

- Use the [PStack verification contracts](docs/pstack.md) for this maintained Python/Tk branch; Tauri parity and real-host proof are separate.
- Keep Python/Tkinter: `app/ui` is presentation, `app/application` owns workflows, `app/domain` holds classification and immutable move rules, and `app/infrastructure` provides filesystem/media/SQLite adapters. Preserve the `drive_catalog.py` launcher and catalog compatibility.
- Run `python3 -m unittest discover -v`. For a native package, [.github/workflows/build-bundles.yml](.github/workflows/build-bundles.yml) uses Python 3.15, `python -m pip install -r packaging/requirements.txt`, and `python packaging/build.py`; smoke it with a temporary catalog. Verify host-specific behavior separately and do not publish a tag as part of an unrelated change.
- Use disposable files for scanning, organizer, move, and Trash tests. Keep preview and non-overwrite safeguards for file operations; never test against a real attached drive or user catalog. FFmpeg/Pillow remain optional for source runs; online lookups are explicit and must not upload a path or file.
- Keep new strings localizable in en, pt-BR, and es without changing catalog values; document any file-operation state/invariant changes and test rollback or failure handling.
