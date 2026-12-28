use std::{fs, path::{Path, PathBuf}};

use rusqlite::{params, Connection, OpenFlags, OptionalExtension};
use serde_json::{json, Value};

use super::{FreshError, ScannedVideo};

const APP_ID: i32 = 0x44434154; // DCAT
const VERSION: i32 = 1;
const SCHEMA: &str = "
    CREATE TABLE source (
        id INTEGER PRIMARY KEY,
        root TEXT NOT NULL UNIQUE,
        label TEXT NOT NULL
    );
    CREATE TABLE video (
        source_id INTEGER NOT NULL REFERENCES source(id),
        relative_path TEXT NOT NULL,
        title TEXT NOT NULL,
        kind TEXT NOT NULL CHECK(kind IN ('video', 'episode')),
        size INTEGER NOT NULL CHECK(size >= 0),
        PRIMARY KEY(source_id, relative_path)
    ) STRICT;
";

fn storage<T>(result: rusqlite::Result<T>) -> Result<T, FreshError> {
    result.map_err(|_| FreshError::StoreUnavailable)
}

// Resolve directory aliases (e.g. macOS /var), never the database filename.
// SQLite still rejects symlinked files with SQLITE_OPEN_NOFOLLOW.
pub(super) fn catalog_path(path: &Path) -> Result<PathBuf, FreshError> {
    let filename = path.file_name().ok_or(FreshError::InvalidInput)?;
    let parent = path.parent().filter(|parent| !parent.as_os_str().is_empty()).unwrap_or(Path::new("."));
    let parent = parent.canonicalize().map_err(|_| FreshError::StoreUnavailable)?;
    Ok(parent.join(filename))
}

fn open(path: &Path, write: bool, create: bool) -> Result<(Connection, bool), FreshError> {
    let created = match fs::symlink_metadata(path) {
        Ok(metadata) if metadata.is_file() => false,
        Ok(_) => return Err(FreshError::WrongCatalog),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound && write && create => {
            let mut options = fs::OpenOptions::new();
            options.write(true).create_new(true);
            #[cfg(unix)]
            {
                use std::os::unix::fs::OpenOptionsExt;
                options.mode(0o600);
            }
            options.open(path).map_err(|_| FreshError::StoreUnavailable)?;
            true
        }
        Err(_) => return Err(FreshError::StoreUnavailable),
    };
    let flags = if write { OpenFlags::SQLITE_OPEN_READ_WRITE } else { OpenFlags::SQLITE_OPEN_READ_ONLY };
    let conn = storage(Connection::open_with_flags(path, flags | OpenFlags::SQLITE_OPEN_NOFOLLOW))?;
    storage(conn.pragma_update(None, "trusted_schema", false))?;
    storage(conn.pragma_update(None, "foreign_keys", true))?;
    if !created {
        let id: i32 = conn.pragma_query_value(None, "application_id", |row| row.get(0))
            .map_err(|_| FreshError::WrongCatalog)?;
        let version: i32 = conn.pragma_query_value(None, "user_version", |row| row.get(0))
            .map_err(|_| FreshError::WrongCatalog)?;
        if id != APP_ID || version != VERSION {
            return Err(FreshError::WrongCatalog);
        }
    }
    Ok((conn, created))
}

pub(super) fn insert(path: &Path, root: &str, label: &str, videos: &[ScannedVideo]) -> Result<i64, FreshError> {
    let (mut conn, created) = open(path, true, true)?;
    let tx = storage(conn.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate))?;
    if created {
        storage(tx.execute_batch(SCHEMA))?;
        storage(tx.pragma_update(None, "application_id", APP_ID))?;
        storage(tx.pragma_update(None, "user_version", VERSION))?;
    }
    let inserted = storage(tx.execute(
        "INSERT INTO source(root, label) VALUES (?1, ?2) ON CONFLICT(root) DO NOTHING",
        params![root, label],
    ))?;
    if inserted == 0 {
        return Err(FreshError::SourceExists);
    }
    let id = tx.last_insert_rowid();
    {
        let mut statement = storage(tx.prepare(
            "INSERT INTO video(source_id, relative_path, title, kind, size) VALUES (?1, ?2, ?3, ?4, ?5)",
        ))?;
        for row in videos {
            storage(statement.execute(params![id, row.relative_path, row.title, row.kind, row.size]))?;
        }
    }
    storage(tx.commit())?;
    Ok(id)
}

pub(super) fn validate_search(query: &str, limit: u32) -> Result<(), FreshError> {
    if query.len() > 256 || query.chars().any(char::is_control) || !(1..=100).contains(&limit) {
        return Err(FreshError::InvalidInput);
    }
    Ok(())
}

pub fn search(db: &Path, query: &str, offset: u32, limit: u32) -> Result<Value, FreshError> {
    validate_search(query, limit)?;
    let (conn, _) = open(&catalog_path(db)?, false, false)?;
    storage(conn.pragma_update(None, "query_only", true))?;
    let mut statement = storage(conn.prepare(
        "SELECT source.id, source.label, video.relative_path, video.title, video.kind, video.size
           FROM video JOIN source ON video.source_id = source.id
          WHERE instr(lower(video.title), lower(?1)) > 0
             OR instr(lower(source.label), lower(?1)) > 0
             OR instr(lower(video.relative_path), lower(?1)) > 0
          ORDER BY source.id, video.relative_path
          LIMIT ?2 OFFSET ?3",
    ))?;
    let query = query.trim();
    let rows = storage(statement.query_map(params![query, limit + 1, offset], |row| {
        Ok(json!({
            "sourceId": row.get::<_, i64>(0)?, "drive": row.get::<_, String>(1)?,
            "relativePath": row.get::<_, String>(2)?, "title": row.get::<_, String>(3)?,
            "kind": row.get::<_, String>(4)?, "sizeBytes": row.get::<_, i64>(5)?
        }))
    }))?;
    let mut rows = storage(rows.collect::<rusqlite::Result<Vec<_>>>())?;
    let has_more = rows.len() > limit as usize;
    rows.truncate(limit as usize);
    Ok(json!({"rows": rows, "hasMore": has_more}))
}


/// A compare-and-swap snapshot: path, label, and prior rows. Read in one
/// transaction, then compare in the write transaction after enumeration.
#[derive(Debug, PartialEq, Eq)]
pub(super) struct SourceSnapshot {
    pub(super) root: String,
    label: String,
    rows: Vec<(String, String, String, i64)>,
}

fn snapshot(conn: &Connection, id: i64) -> Result<SourceSnapshot, FreshError> {
    let (root, label) = storage(conn.query_row(
        "SELECT root, label FROM source WHERE id = ?1", [id],
        |row| Ok((row.get(0)?, row.get(1)?)),
    ).optional())?.ok_or(FreshError::SourceNotFound)?;
    let mut stmt = storage(conn.prepare(
        "SELECT relative_path, title, kind, size FROM video
         WHERE source_id = ?1 ORDER BY relative_path",
    ))?;
    let rows = storage(stmt.query_map([id], |row| {
        Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?))
    }))?;
    Ok(SourceSnapshot { root, label, rows: storage(rows.collect())? })
}

pub(super) fn read_source(path: &Path, id: i64) -> Result<SourceSnapshot, FreshError> {
    let (mut conn, _) = open(path, false, false)?;
    let tx = storage(conn.transaction())?;
    let saved = snapshot(&tx, id)?;
    storage(tx.commit())?;
    Ok(saved)
}

pub(super) fn replace_source(
    path: &Path, id: i64, expected: &SourceSnapshot, videos: &[ScannedVideo],
    cancelled: &mut impl FnMut(usize) -> bool,
) -> Result<(), FreshError> {
    // A disappearing database is an error, never a reason to create one.
    let (mut conn, _) = open(path, true, false)?;
    let tx = storage(conn.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate))?;
    if &snapshot(&tx, id)? != expected {
        return Err(FreshError::SourceChanged);
    }
    if cancelled(videos.len()) {
        return Err(FreshError::ScanCancelled);
    }
    storage(tx.execute("DELETE FROM video WHERE source_id = ?1", [id]))?;
    {
        let mut statement = storage(tx.prepare(
            "INSERT INTO video(source_id, relative_path, title, kind, size) VALUES (?1, ?2, ?3, ?4, ?5)",
        ))?;
        for row in videos {
            if cancelled(videos.len()) {
                return Err(FreshError::ScanCancelled);
            }
            storage(statement.execute(params![id, row.relative_path, row.title, row.kind, row.size]))?;
        }
    }
    // Last cancellation checkpoint. Once commit begins, success is final.
    if cancelled(videos.len()) {
        return Err(FreshError::ScanCancelled);
    }
    storage(tx.commit())
}
