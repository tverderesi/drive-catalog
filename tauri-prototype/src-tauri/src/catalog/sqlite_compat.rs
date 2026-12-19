//! Read-only adapter for standalone SQLite backups.
use rusqlite::{params, Connection, OpenFlags};
use std::{fs::File, io::Read, path::Path, time::Duration};

use super::backup::{BackupReader, CatalogSummary, DuplicateBackupCopy, DuplicateBackupGroup, DuplicateBackupPage, DuplicateBackupReader, DuplicateBackupResult, OrganizedBackupReader, OrganizedBackupRow, OrganizedTitlePage, Page};

pub struct SqliteBackup<'a>(pub &'a Path);

impl BackupReader for SqliteBackup<'_> {
    type Error = rusqlite::Error;

    fn read(&self, page: Page) -> rusqlite::Result<Vec<CatalogSummary>> {
        let db = open_read_only(self.0)?;
        read_page(&db, page)
    }
}

impl OrganizedBackupReader for SqliteBackup<'_> {
    type Error = rusqlite::Error;

    fn read_organized(&self, page: OrganizedTitlePage) -> rusqlite::Result<Vec<OrganizedBackupRow>> {
        let db = open_read_only(self.0)?;
        let page = page.0;
        // Filter explicitly saved titles and categories before applying the page.
        // Keep absolute/malformed paths outside this projection. Never read a mount
        // or export raw metadata, roots, artwork, or notes.
        let mut statement = db.prepare(
            "WITH source AS (
                SELECT f.drive, f.path, f.size, f.resolution,
                       replace(f.path, char(92), '/') AS relative_path,
                       CASE WHEN length(CAST(d.fields AS blob)) <= 16384 AND json_valid(d.fields)
                            THEN d.fields END AS metadata
                  FROM files f JOIN drives ON drives.label = f.drive
                  JOIN file_details d ON d.drive = f.drive AND d.path = f.path
             ), tagged AS (
                SELECT *, json_extract(metadata, '$.Title') AS title,
                          json_extract(metadata, '$.Category') AS category
                  FROM source
             )
             SELECT drive, relative_path, size, category, resolution FROM tagged
             WHERE json_type(metadata, '$.Title') = 'text' AND instr(lower(title), lower(?3)) > 0
               AND category IN ('Disc images', 'Games', 'Movies & videos', 'Other', 'Pictures', 'Software', 'TV shows')
               AND typeof(size) = 'integer' AND size >= 0
               AND length(drive) BETWEEN 1 AND 255 AND length(resolution) <= 128
               AND length(relative_path) BETWEEN 1 AND 2048
               AND instr(relative_path, char(0)) = 0 AND instr(relative_path, ':') = 0
               AND instr('/' || relative_path || '/', '//') = 0
               AND instr('/' || relative_path || '/', '/../') = 0
               AND instr('/' || relative_path || '/', '/./') = 0
             ORDER BY category, drive, path LIMIT ?1 OFFSET ?2",
        )?;
        let rows = statement.query_map(params![page.limit, page.offset, page.search], |row| {
            Ok(OrganizedBackupRow {
                drive: row.get(0)?,
                relative_path: row.get(1)?,
                size_bytes: u64::try_from(row.get::<_, i64>(2)?)
                    .map_err(|_| rusqlite::Error::InvalidQuery)?,
                category: row.get(3)?,
                resolution: row.get(4)?,
            })
        })?;
        rows.collect()
    }
}

impl DuplicateBackupReader for SqliteBackup<'_> {
    type Error = rusqlite::Error;

    fn read_duplicates(&self, page: DuplicateBackupPage) -> rusqlite::Result<DuplicateBackupResult> {
        let db = open_read_only(self.0)?;
        let mut statement = db.prepare(include_str!("duplicate-backup.sql"))?;
        let mut rows = statement.query(params![page.title, page.drive, page.category, page.limit, page.offset])?;
        let mut groups: Vec<DuplicateBackupGroup> = Vec::new();
        let mut has_more = false;
        while let Some(row) = rows.next()? {
            let match_key: String = row.get(0)?;
            if !groups.last().is_some_and(|group| group.match_key == match_key) {
                groups.push(DuplicateBackupGroup {
                    match_key,
                    total_copies: row.get(1)?,
                    copies: Vec::new(),
                });
            }
            groups.last_mut().ok_or(rusqlite::Error::InvalidQuery)?.copies.push(DuplicateBackupCopy {
                drive: row.get(2)?,
                relative_path: row.get(3)?,
                size_bytes: u64::try_from(row.get::<_, i64>(4)?).map_err(|_| rusqlite::Error::InvalidQuery)?,
                resolution: row.get(5)?,
                quality: row.get(6)?,
            });
            has_more = row.get(7)?;
        }
        Ok(DuplicateBackupResult { groups, has_more })
    }
}

fn open_read_only(path: &Path) -> rusqlite::Result<Connection> {
    if !std::fs::metadata(path).is_ok_and(|metadata| metadata.is_file()) {
        return Err(rusqlite::Error::InvalidQuery);
    }
    // A WAL-mode database can require sidecar files even when opened read-only.
    // This entry point only supports an explicitly prepared standalone backup.
    let mut header = [0; 20];
    File::open(path)
        .and_then(|mut file| {
            if !file.metadata()?.is_file() {
                return Err(std::io::ErrorKind::InvalidInput.into());
            }
            file.read_exact(&mut header)
        })
        .map_err(|_| rusqlite::Error::InvalidQuery)?;
    if &header[..16] != b"SQLite format 3\0" || header[18..20] != [1, 1] {
        return Err(rusqlite::Error::InvalidQuery);
    }
    let db = Connection::open_with_flags(
        path,
        OpenFlags::SQLITE_OPEN_READ_ONLY | OpenFlags::SQLITE_OPEN_NO_MUTEX,
    )?;
    db.busy_timeout(Duration::from_millis(100))?;
    db.pragma_update(None, "trusted_schema", false)?;
    db.pragma_update(None, "query_only", true)?;
    Ok(db)
}

fn read_page(db: &Connection, page: Page) -> rusqlite::Result<Vec<CatalogSummary>> {
    let mut stmt = db.prepare(
        "WITH source AS (
           SELECT f.drive, f.path, f.size,
             CASE WHEN length(d.fields) <= 16384 AND json_valid(d.fields)
                  THEN CASE WHEN json_type(d.fields, '$.Title') = 'text'
                            THEN nullif(trim(json_extract(d.fields, '$.Title')), '') END
             END AS title
           FROM files f LEFT JOIN file_details d ON f.drive = d.drive AND f.path = d.path
         )
         SELECT drive, size, title FROM source
         WHERE ?3 = '' OR instr(lower(title), lower(?3)) > 0
         ORDER BY drive ASC, path ASC LIMIT ?1 OFFSET ?2",
    )?;
    let rows = stmt.query_map(params![page.limit, page.offset, page.search], |row| {
        let title = row.get(2)?;
        let sqlite_bytes: i64 = row.get(1)?;
        let bytes = u64::try_from(sqlite_bytes)
            .map_err(|_| rusqlite::Error::IntegralValueOutOfRange(1, sqlite_bytes))?;
        Ok(CatalogSummary {
            drive: row.get(0)?,
            bytes,
            title,
        })
    })?;
    rows.collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn missing_database_is_never_created() {
        let path = std::env::temp_dir().join(format!("missing-tk-backup-{}", std::process::id()));
        assert!(!path.exists());
        assert!(SqliteBackup(&path).read(Page::new(0, 5, "").unwrap()).is_err());
        assert!(!path.exists());
    }

    #[test]
    fn explicit_backup_projection_keeps_tk_bytes_and_does_not_export_paths() {
        let Some(path) = std::env::var_os("DRIVE_CATALOG_SQLITE_FIXTURE") else {
            assert!(std::env::var_os("CI").is_none(), "CI must generate the Tk fixture");
            return;
        };
        let path = Path::new(&path);
        let original = fs::read(path).unwrap();
        let source = SqliteBackup(path);
        assert_eq!(source.read(Page::new(0, 2, "").unwrap()).unwrap()[0].title.as_deref(), Some("Original title"));
        assert_eq!(source.read(Page::new(2, 2, "").unwrap()).unwrap()[0].bytes, 720);
        assert!(source.read(Page::new(3, 1, "").unwrap()).unwrap().is_empty());
        let matches = source.read(Page::new(0, 5, "EDITED").unwrap()).unwrap();
        assert_eq!(matches.len(), 1);
        assert_eq!(matches[0].title.as_deref(), Some("Edited in Tk"));
        assert!(!serde_json::to_string(&matches[0].json()).unwrap().contains("private-folder"));
        let db = open_read_only(path).unwrap();
        assert!(db.execute("DELETE FROM files", []).is_err());
        drop(db);
        assert_eq!(fs::read(path).unwrap(), original);
    }
}
