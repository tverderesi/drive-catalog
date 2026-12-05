"""Read-side repository: all inventory and detail queries used by the UI."""
from contextlib import closing
from app.infrastructure.database import open_db


class CatalogRepository:
    def __init__(self, database):
        self.database = database

    def summary(self):
        with closing(open_db(self.database)) as db:
            labels = [row[0] for row in db.execute("SELECT label FROM drives ORDER BY label COLLATE NOCASE")]
            total, size = db.execute("SELECT COUNT(*), COALESCE(SUM(size), 0) FROM files").fetchone()
        return labels, total, size

    def file_details(self, label, relative):
        with closing(open_db(self.database)) as db:
            drive = db.execute("SELECT root, scanned FROM drives WHERE label=?", (label,)).fetchone()
            details = db.execute("SELECT fields, artwork FROM file_details WHERE drive=? AND path=?",
                                 (label, relative)).fetchone()
        return drive, details

    def drive_root(self, label):
        with closing(open_db(self.database)) as db:
            row = db.execute("SELECT root FROM drives WHERE label=?", (label,)).fetchone()
        return row[0] if row else None

    def search(self, search, drive, category, *, reviewing=False, organized=False):
        match = """(instr(fold(files.path), ?) > 0 OR instr(fold(COALESCE(fields, '')), ?) > 0)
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
                        GROUP BY match_key HAVING COUNT(*) > 1
                            AND MAX(CASE WHEN {match} THEN 1 ELSE 0 END) = 1
                    )
                    SELECT files.*, root, fields, best, lowest FROM files
                    JOIN matching_groups USING(match_key) JOIN drives ON label = files.drive
                    LEFT JOIN file_details ON (file_details.drive, file_details.path) = (files.drive, files.path)
                    ORDER BY match_key, quality DESC, files.drive, files.path LIMIT 2001
                """, params).fetchall()
            else:
                order = "content_type(files.path, root, fields), files.drive, files.path" if organized else "files.drive, files.path"
                rows = db.execute(f"""
                    SELECT files.*, root, fields {source} WHERE {match}
                    ORDER BY {order} LIMIT 2001
                """, params).fetchall()
        return rows
