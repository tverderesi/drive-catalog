"""SQLite catalog schema and connections."""
import sqlite3
from contextlib import closing
from app.domain.classification import content_type, ignored_entry

def open_db(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.create_function("fold", 1, str.casefold, deterministic=True)
    db.create_function("content_type", 3, content_type, deterministic=True)
    db.create_function("ignored_entry", 3, ignored_entry, deterministic=True)
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize(database):
    database.parent.mkdir(parents=True, exist_ok=True)
    with closing(open_db(database)) as db:
        db.executescript("""
            PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS drives (
                label TEXT PRIMARY KEY, root TEXT NOT NULL, scanned TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS files (
                drive TEXT REFERENCES drives(label), path TEXT, size INTEGER,
                match_key TEXT, quality INTEGER, resolution TEXT,
                PRIMARY KEY (drive, path)
            );
            CREATE INDEX IF NOT EXISTS files_match ON files(match_key);
            CREATE TABLE IF NOT EXISTS metadata_overrides (
                drive TEXT REFERENCES drives(label), path TEXT NOT NULL, fields TEXT NOT NULL, artwork BLOB,
                PRIMARY KEY (drive, path)
            );
            CREATE TABLE IF NOT EXISTS show_details (
                show_key TEXT PRIMARY KEY, title TEXT NOT NULL, year TEXT NOT NULL,
                genre TEXT NOT NULL, overview TEXT NOT NULL, artwork BLOB
            );
            CREATE TABLE IF NOT EXISTS file_details (
                drive TEXT NOT NULL, path TEXT NOT NULL, fields TEXT NOT NULL,
                artwork BLOB, PRIMARY KEY (drive, path),
                FOREIGN KEY (drive, path) REFERENCES files(drive, path) ON DELETE CASCADE
            );
        """)
        if "artwork" not in {row[1] for row in db.execute("PRAGMA table_info(metadata_overrides)")}:
            db.execute("ALTER TABLE metadata_overrides ADD COLUMN artwork BLOB")
        db.commit()


