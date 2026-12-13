"""Read-side repository: all inventory and detail queries used by the UI."""
from contextlib import closing
from app.infrastructure.database import open_db


class CatalogRepository:
    def __init__(self, database):
        self.database = database

    def summary(self):
        with closing(open_db(self.database)) as db:
            labels = [row[0] for row in db.execute("SELECT label FROM drives ORDER BY label COLLATE NOCASE")]
            total, size = db.execute("""SELECT COUNT(*), COALESCE(SUM(size), 0) FROM files
                JOIN drives ON label=files.drive LEFT JOIN file_details USING(drive,path)
                WHERE NOT ignored_entry(files.path, root, fields)""").fetchone()
        return labels, total, size

    def file_details(self, label, relative):
        with closing(open_db(self.database)) as db:
            drive = db.execute("SELECT root, scanned FROM drives WHERE label=?", (label,)).fetchone()
            details = db.execute("SELECT fields, artwork FROM file_details WHERE drive=? AND path=?",
                                 (label, relative)).fetchone()
        return drive, details

    def cover_artwork(self, entries):
        """Read one bounded gallery page by exact key; no file-system or network access."""
        if len(entries) > 24:
            raise ValueError("Artwork requests must fit one gallery page.")
        if not entries:
            return {}
        placeholders = ", ".join("(?, ?)" for _ in entries)
        params = [part for entry in entries for part in entry]
        with closing(open_db(self.database)) as db:
            rows = db.execute(f"""WITH requested(drive, path) AS (VALUES {placeholders})
                SELECT details.drive, details.path, details.artwork
                FROM requested JOIN file_details AS details USING (drive, path)
                WHERE length(details.artwork) BETWEEN 1 AND 1048576""", params)
            return {(row["drive"], row["path"]): row["artwork"] for row in rows}

    def drive_root(self, label):
        with closing(open_db(self.database)) as db:
            row = db.execute("SELECT root FROM drives WHERE label=?", (label,)).fetchone()
        return row[0] if row else None

    def search(self, search, drive, category, *, reviewing=False, organized=False):
        match = """NOT ignored_entry(files.path, root, fields) AND (instr(fold(files.path), ?) > 0 OR instr(fold(COALESCE(fields, '')), ?) > 0)
                   AND (? = '' OR files.drive = ?)
                   AND (? = 'All types' OR content_type(files.path, root, fields) = ?)"""
        source = """FROM files JOIN drives ON label = files.drive
                    LEFT JOIN file_details ON (file_details.drive, file_details.path) = (files.drive, files.path)"""
        params = (search, search, drive, drive, category, category)
        with closing(open_db(self.database)) as db:
            if reviewing:
                rows = db.execute(f"""
                    WITH matching_groups AS (
                        SELECT match_key, MAX(quality) AS best, MIN(quality) AS lowest
                        {source}
                        WHERE NOT ignored_entry(files.path, root, fields)
                        GROUP BY match_key HAVING COUNT(*) > 1
                            AND MAX(CASE WHEN {match} THEN 1 ELSE 0 END) = 1
                    )
                    SELECT files.*, root, fields, best, lowest FROM files
                    JOIN matching_groups USING(match_key) JOIN drives ON label = files.drive
                    LEFT JOIN file_details ON (file_details.drive, file_details.path) = (files.drive, files.path)
                    WHERE NOT ignored_entry(files.path, root, fields)
                    ORDER BY match_key, quality DESC, files.drive, files.path LIMIT 2001
                """, params).fetchall()
            else:
                order = "content_type(files.path, root, fields), files.drive, files.path" if organized else "files.drive, files.path"
                rows = db.execute(f"""
                    SELECT files.*, root, fields,
                           COALESCE(length(artwork) BETWEEN 1 AND 1048576, 0) AS has_artwork
                    {source} WHERE {match}
                    ORDER BY {order} LIMIT 2001
                """, params).fetchall()
        return rows

    def update_metadata(self, label, relative, updates, *, artwork=None, online=False):
        """Save catalog-only edits and preserve them across rescans."""
        import json
        from app.domain.metadata import EDITABLE_TAGS, ONLINE_TAGS
        allowed = (*EDITABLE_TAGS, *ONLINE_TAGS) if online else EDITABLE_TAGS
        if any(key not in allowed for key in updates):
            raise ValueError("Unsupported editable metadata field.")
        with closing(open_db(self.database)) as db, db:
            self._write_metadata(db, label, relative, updates, artwork)

    def update_metadata_batch(self, entries, updates):
        from app.domain.classification import LIBRARY_CATEGORIES
        from app.domain.metadata import BULK_TAGS
        if "Category" in updates and updates["Category"] not in LIBRARY_CATEGORIES[1:]:
            raise ValueError("Select a valid library media type.")
        keys = tuple(dict.fromkeys(entries))
        if not 2 <= len(keys) <= 2000 or not updates or any(key not in BULK_TAGS for key in updates):
            raise ValueError("Select at least two files and use shared metadata fields.")
        with closing(open_db(self.database)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for label, relative in keys:
                if "Show" in updates:
                    row = db.execute("""SELECT content_type(files.path, root, fields)
                        FROM files JOIN drives ON files.drive = drives.label
                        LEFT JOIN file_details USING (drive, path) WHERE files.drive=? AND files.path=?""",
                        (label, relative)).fetchone()
                    if not row or row[0] != "TV shows":
                        raise ValueError("Show name can only be changed for TV episodes.")
                self._write_metadata(db, label, relative, updates, None)
        return len(keys)

    @staticmethod
    def _write_metadata(db, label, relative, updates, artwork):
        import json
        if not db.execute('SELECT 1 FROM files WHERE drive=? AND path=?', (label, relative)).fetchone():
            raise ValueError('This catalog entry no longer exists.')
        row = db.execute('SELECT fields FROM file_details WHERE drive=? AND path=?', (label, relative)).fetchone()
        fields = json.loads(row['fields']) if row else {}
        row = db.execute('SELECT fields FROM metadata_overrides WHERE drive=? AND path=?', (label, relative)).fetchone()
        overrides = json.loads(row['fields']) if row else {}
        overrides.update(updates)
        for key, value in updates.items():
            if value:
                fields[key] = value
            else:
                fields.pop(key, None)
        db.execute('''INSERT INTO metadata_overrides(drive, path, fields, artwork) VALUES(?, ?, ?, ?)
            ON CONFLICT(drive, path) DO UPDATE SET fields=excluded.fields, artwork=COALESCE(excluded.artwork,metadata_overrides.artwork)''', (label, relative, json.dumps(overrides, ensure_ascii=False), artwork))
        db.execute('''INSERT INTO file_details(drive, path, fields, artwork) VALUES(?, ?, ?, ?)
            ON CONFLICT(drive, path) DO UPDATE SET fields=excluded.fields, artwork=COALESCE(excluded.artwork,file_details.artwork)''', (label, relative, json.dumps(fields, ensure_ascii=False), artwork))
