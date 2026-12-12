"""Bounded SQLite read model for the local MCP process."""

from contextlib import closing, contextmanager
from pathlib import Path, PureWindowsPath
import sqlite3

from app.domain.classification import content_type, ignored_entry

MAX_RESULTS = 50


class CatalogReadError(Exception):
    """A deliberately path-free error for the MCP boundary."""


def safe_path(value):
    if not isinstance(value, str) or not value or len(value) > 512:
        return None
    path = value.replace("\\", "/")
    if PureWindowsPath(value).drive or path.startswith("/") or any(ord(c) < 32 or ord(c) == 127 for c in path):
        return None
    if any(not part or part in {".", ".."} or ":" in part for part in path.split("/")):
        return None
    return path


def safe_label(value):
    return isinstance(value, str) and bool(value.strip()) and safe_path(value) == value and "/" not in value and len(value) <= 128


@contextmanager
def readonly_catalog(path):
    """Open only an existing DB; never initialize, migrate, or checkpoint it."""
    try:
        path = Path(path).resolve(strict=True)
        if not path.is_file():
            raise OSError
        uri = f"{path.as_uri()}?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA temp_store=MEMORY")
            db.row_factory = sqlite3.Row
            db.create_function("fold", 1, str.casefold, deterministic=True)
            db.create_function("mcp_path", 1, safe_path, deterministic=True)
            db.create_function("mcp_label", 1, safe_label, deterministic=True)
            db.create_function("content_type", 3, content_type, deterministic=True)
            db.create_function("ignored_entry", 3, ignored_entry, deterministic=True)
            budget = 2500

            def stop_if_over_budget():
                nonlocal budget
                budget -= 1
                return budget <= 0

            db.set_progress_handler(stop_if_over_budget, 1000)
            schema = db.execute(
                "SELECT name, type FROM sqlite_schema WHERE name IN ('drives','files','file_details')"
            ).fetchall()
            if len(schema) != 3 or any(row["type"] != "table" for row in schema):
                raise CatalogReadError("The selected file is not a compatible Drive Catalog database.")
            yield db
    except (OSError, RuntimeError, sqlite3.Error) as error:
        raise CatalogReadError("The selected catalog could not be read. Check the file or narrow the query.") from error


def list_drives(path, limit):
    with readonly_catalog(path) as db:
        rows = db.execute(
            "SELECT label FROM drives WHERE mcp_label(label) ORDER BY fold(label), label LIMIT ?",
            (limit + 1,),
        ).fetchall()
    return {"drives": [row["label"] for row in rows[:limit]], "truncated": len(rows) > limit}


def search_files(path, query, drive, limit):
    # Search only path and the optional editable Title/Show, never raw metadata.
    with readonly_catalog(path) as db:
        rows = db.execute("""
            SELECT files.drive AS drive, mcp_path(files.path) AS relative_path,
                   CASE WHEN typeof(files.size) = 'integer' AND files.size >= 0 THEN files.size END AS size_bytes,
                   content_type(files.path, drives.root, file_details.fields) AS category
            FROM files JOIN drives ON drives.label = files.drive
            LEFT JOIN file_details ON (file_details.drive, file_details.path) = (files.drive, files.path)
            WHERE mcp_label(files.drive) AND mcp_path(files.path) IS NOT NULL
              AND (? IS NULL OR files.drive = ?)
              AND NOT ignored_entry(files.path, drives.root, file_details.fields)
              AND (instr(fold(files.path), ?) > 0 OR CASE WHEN json_valid(file_details.fields) THEN
                   instr(fold(COALESCE(CAST(json_extract(file_details.fields, '$.Title') AS TEXT), '')), ?) > 0 OR
                   instr(fold(COALESCE(CAST(json_extract(file_details.fields, '$.Show') AS TEXT), '')), ?) > 0
                   ELSE 0 END)
            ORDER BY fold(files.drive), files.drive, fold(files.path), files.path
            LIMIT ?
        """, (drive, drive, query.casefold(), query.casefold(), query.casefold(), limit + 1)).fetchall()
    return {"files": [dict(row) for row in rows[:limit]], "truncated": len(rows) > limit}
