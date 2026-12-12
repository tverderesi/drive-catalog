"""Read drive inventory and atomically rename only its local catalog label."""

from contextlib import closing

from app.domain.drive_labels import PREFIXES, validate_label
from app.infrastructure.database import open_db


def available_label(db, candidate, previous=None):
    return validate_label(candidate, (row[0] for row in db.execute("SELECT label FROM drives")), previous)


class DriveRegistry:
    def __init__(self, database):
        self.database = database

    def rows(self):
        with closing(open_db(self.database)) as db:
            return db.execute("""
                SELECT label, root, scanned, COUNT(files.path) AS files,
                       COALESCE(SUM(files.size), 0) AS bytes
                FROM drives LEFT JOIN files ON files.drive = drives.label
                GROUP BY label ORDER BY label COLLATE NOCASE
            """).fetchall()

    def suggested_category(self, label):
        with closing(open_db(self.database)) as db:
            types = {row[0] for row in db.execute("""
                SELECT DISTINCT content_type(files.path, drives.root, file_details.fields)
                FROM files JOIN drives ON drives.label = files.drive
                LEFT JOIN file_details ON (file_details.drive, file_details.path) = (files.drive, files.path)
                WHERE drives.label = ?
            """, (label,))}
        types &= PREFIXES.keys()
        return next(iter(types)) if len(types) == 1 else "Mixed" if types else "General"

    def rename(self, previous, candidate):
        with closing(open_db(self.database)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            label = available_label(db, candidate, previous)
            db.execute("PRAGMA defer_foreign_keys = ON")
            if not db.execute("UPDATE drives SET label = ? WHERE label = ?", (label, previous)).rowcount:
                raise ValueError("That drive is no longer in the catalog.")
            for statement in (
                "UPDATE files SET drive = ? WHERE drive = ?",
                "UPDATE file_details SET drive = ? WHERE drive = ?",
                "UPDATE metadata_overrides SET drive = ? WHERE drive = ?",
            ):
                db.execute(statement, (label, previous))
        return label
