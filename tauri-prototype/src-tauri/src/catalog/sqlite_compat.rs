//! Read-side compatibility test only. No path or command is exposed to the UI.
use rusqlite::{params, Connection, OpenFlags};
use std::{fs, path::Path, time::Duration};

#[derive(Debug, PartialEq, Eq)]
struct CatalogSummary {
    drive: String,
    bytes: u64,
    title: Option<String>,
}

const MAX_PAGE: u32 = 100;
const MAX_OFFSET: u32 = 2000;

fn open_read_only(path: &Path) -> rusqlite::Result<Connection> {
    let db = Connection::open_with_flags(
        path,
        OpenFlags::SQLITE_OPEN_READ_ONLY | OpenFlags::SQLITE_OPEN_NO_MUTEX,
    )?;
    db.busy_timeout(Duration::from_millis(100))?;
    db.pragma_update(None, "trusted_schema", false)?;
    db.pragma_update(None, "query_only", true)?;
    Ok(db)
}

fn read_page(db: &Connection, offset: u32, limit: u32) -> rusqlite::Result<Vec<CatalogSummary>> {
    if !(1..=MAX_PAGE).contains(&limit) || offset > MAX_OFFSET {
        return Err(rusqlite::Error::InvalidQuery);
    }
    let mut stmt = db.prepare(
        "SELECT f.drive, f.size,
                CASE WHEN length(d.fields) <= 16384 THEN d.fields END
         FROM files f LEFT JOIN file_details d ON f.drive = d.drive AND f.path = d.path
         ORDER BY f.drive ASC, f.path ASC LIMIT ?1 OFFSET ?2",
    )?;
    let rows = stmt.query_map(params![limit, offset], |row| {
        let fields: Option<String> = row.get(2)?;
        let title = fields
            .and_then(|json| serde_json::from_str::<serde_json::Value>(&json).ok())
            .and_then(|value| value.get("Title").and_then(|title| title.as_str()).map(str::to_owned))
            .filter(|title| !title.trim().is_empty());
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

#[test]
fn missing_database_is_never_created() {
    let missing = std::env::temp_dir().join(format!(
        "drive-catalog-missing-fixture-{}",
        std::process::id()
    ));
    assert!(!missing.exists());
    assert!(open_read_only(&missing).is_err());
    assert!(!missing.exists());
}

#[test]
fn reads_current_tk_schema_without_altering_the_database() {
    let Some(path) = std::env::var_os("DRIVE_CATALOG_SQLITE_FIXTURE") else {
        assert!(std::env::var_os("CI").is_none(), "CI must generate the Tk fixture");
        return;
    };
    let path = Path::new(&path);
    let original = fs::read(path).unwrap();
    let db = open_read_only(path).unwrap();
    let expected = vec![
        CatalogSummary {
            drive: "A-SAMPLE".into(), bytes: 401, title: Some("Original title".into()),
        },
        CatalogSummary {
            drive: "A-SAMPLE".into(), bytes: 402, title: Some("Edited in Tk".into()),
        },
        CatalogSummary {
            drive: "Z-SAMPLE".into(), bytes: 720, title: None,
        },
    ];
    assert_eq!(read_page(&db, 0, 2).unwrap(), expected[0..2]);
    assert_eq!(read_page(&db, 2, 2).unwrap(), expected[2..]);
    assert!(read_page(&db, 3, 1).unwrap().is_empty());
    for (offset, limit) in [(0, 0), (0, MAX_PAGE + 1), (MAX_OFFSET + 1, 1)] {
        assert!(matches!(read_page(&db, offset, limit), Err(rusqlite::Error::InvalidQuery)));
    }
    assert!(db.execute("DELETE FROM files", []).is_err());
    drop(db);
    assert_eq!(fs::read(path).unwrap(), original);
}
