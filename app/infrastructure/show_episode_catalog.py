"""Resolve an entire show's inventory and save exactly the reviewed changes."""

from contextlib import closing
from hashlib import sha256
import json

from app.domain.metadata import visible_metadata
from app.domain.show_episode_metadata import (
    CatalogEpisode, MAX_SHOW_FILES, SHOW_METADATA_FIELDS, episode_coordinates, show_key,
)
from app.infrastructure.database import open_db
from app.infrastructure.repository import CatalogRepository


def _catalog_members(db, key):
    members = []
    rows = db.execute("""
        SELECT files.drive, files.path, files.size, files.match_key, files.quality,
               files.resolution, drives.root, drives.scanned, file_details.fields,
               metadata_overrides.fields AS overrides
        FROM files JOIN drives ON drives.label = files.drive
        LEFT JOIN file_details USING(drive, path)
        LEFT JOIN metadata_overrides USING(drive, path)
        WHERE NOT ignored_entry(files.path, root, file_details.fields)
          AND content_type(files.path, root, file_details.fields) = 'TV shows'
        ORDER BY files.drive, files.path
    """)
    for row in rows:
        tags = visible_metadata(row["path"], json.loads(row["fields"] or "{}"), "TV shows")
        if show_key(str(tags.get("Show") or "")) != key:
            continue
        revision = sha256(json.dumps(tuple(row), ensure_ascii=True).encode()).hexdigest()
        members.append(CatalogEpisode(row["drive"], row["path"], episode_coordinates(row["path"], tags),
                                      str(tags.get("Title") or ""), revision))
        if len(members) > MAX_SHOW_FILES:
            raise ValueError("This show exceeds the batch safety limit. No metadata was changed.")
    return tuple(members)


def show_catalog_members(database, key):
    with closing(open_db(database)) as db:
        return _catalog_members(db, key)


def save_show_episode_plan(database, plan):
    count = plan.matched_count
    if not count:
        raise ValueError("There are no matched episodes to save.")
    with closing(open_db(database)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if _catalog_members(db, plan.key) != tuple(change.target for change in plan.changes):
            raise ValueError("This show's catalog entries changed. Preview again before saving.")
        for change in plan.changes:
            if change.updates:
                fields = dict(change.updates)
                if fields.keys() - SHOW_METADATA_FIELDS or any(
                    not isinstance(value, str) or not value or len(value) > 4000 for value in fields.values()
                ):
                    raise ValueError("The preview included invalid episode metadata.")
                CatalogRepository._write_metadata(db, change.target.drive, change.target.path, fields, None)
    return count
