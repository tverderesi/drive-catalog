"""Catalog-only manual show details and file metadata; independent scopes."""
from contextlib import closing

from app.domain.manual_media import KEEP, REMOVE, ShowDetails, clean_show_details, show_identity
from app.domain.metadata import EDITABLE_TAGS
from app.infrastructure.database import open_db
from app.infrastructure.local_cover import validated_cover
from app.infrastructure.repository import CatalogRepository


def _new_artwork(artwork):
    return None if artwork in (KEEP, REMOVE) else validated_cover(artwork)


class ShowDetailsRepository:
    def __init__(self, database):
        self.database = database

    def get(self, group_key):
        key = show_identity(group_key)
        return self.get_many([key], include_artwork=True).get(key)

    def get_many(self, group_keys, *, include_artwork=False):
        keys = tuple(dict.fromkeys(show_identity(key) for key in group_keys))
        if not keys:
            return {}
        if len(keys) > (24 if include_artwork else 2000):
            raise ValueError("Too many TV shows requested at once.")
        selected = "artwork" if include_artwork else "NULL AS artwork"
        results = {}
        with closing(open_db(self.database)) as db:
            # Keep compatibility with SQLite builds allowing only 999 formals.
            for start in range(0, len(keys), 400):
                batch = keys[start:start + 400]
                placeholders = ",".join("?" for _ in batch)
                for row in db.execute(
                    f"SELECT show_key, title, year, genre, overview, {selected} FROM show_details "
                    f"WHERE show_key IN ({placeholders})", batch
                ):
                    results[row["show_key"]] = ShowDetails(row["title"], row["year"], row["genre"],
                                                           row["overview"], row["artwork"])
        return results

    def save(self, group_key, details, *, artwork=KEEP, expected=...):
        key = show_identity(group_key)
        fields = clean_show_details(details)
        cover = _new_artwork(artwork)
        with closing(open_db(self.database)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if artwork is KEEP or expected is not ...:
                row = db.execute("SELECT title, year, genre, overview, artwork FROM show_details WHERE show_key=?",
                                 (key,)).fetchone()
                current = ShowDetails(*row) if row else None
                if expected is not ... and current != expected:
                    raise ValueError("Show information changed. Preview again before saving.")
                if artwork is KEEP:
                    cover = current.artwork if current else None
            if cover is None and not any((fields.title, fields.year, fields.genre, fields.overview)):
                db.execute("DELETE FROM show_details WHERE show_key=?", (key,))
                return
            db.execute("""
                INSERT INTO show_details(show_key,title,year,genre,overview,artwork) VALUES(?,?,?,?,?,?)
                ON CONFLICT(show_key) DO UPDATE SET title=excluded.title, year=excluded.year,
                    genre=excluded.genre, overview=excluded.overview, artwork=excluded.artwork
                """, (key, fields.title, fields.year, fields.genre, fields.overview, cover))


def save_file_info(database, drive, path, changes, *, artwork=KEEP):
    """Apply explicit catalog-only file details and an independent one-file cover."""
    for name, value in changes.items():
        if name not in (*EDITABLE_TAGS, "Overview") or not isinstance(value, str) or len(value) > 4000 or "\x00" in value:
            raise ValueError("One of the file metadata fields is not supported.")
    if not changes and artwork is KEEP:
        return
    cover = _new_artwork(artwork)
    with closing(open_db(database)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        CatalogRepository._write_metadata(db, drive, path, changes, cover)
        if artwork is REMOVE:
            for table in ("metadata_overrides", "file_details"):
                db.execute(f"UPDATE {table} SET artwork=NULL WHERE drive=? AND path=?", (drive, path))
