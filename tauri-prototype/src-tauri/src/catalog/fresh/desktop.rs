//! App-owned fresh catalog paths, with no implicit disk or legacy migration.
use std::{fs, io::ErrorKind, path::Path};

use super::{add_source, search, FreshError};

const CATALOG_FILE: &str = "fresh-catalog.sqlite3";

pub fn browse(
    app_dir: &Path,
    query: &str,
    offset: u32,
    limit: u32,
) -> Result<serde_json::Value, FreshError> {
    super::sqlite::validate_search(query, limit)?;
    let database = app_dir.join(CATALOG_FILE);
    match fs::symlink_metadata(&database) {
        Ok(_) => {
            let mut result = search(&database, query, offset, limit)?;
            result["hasStore"] = true.into();
            Ok(result)
        }
        Err(error) if error.kind() == ErrorKind::NotFound => {
            Ok(serde_json::json!({"rows": [], "hasMore": false, "hasStore": false}))
        }
        Err(_) => Err(FreshError::StoreUnavailable),
    }
}

fn source_label(root: &Path) -> Result<String, FreshError> {
    if let Some(name) = root.file_name().and_then(|name| name.to_str()) {
        return Ok(name.to_owned());
    }
    #[cfg(windows)]
    if let Some(std::path::Component::Prefix(prefix)) = root.components().next() {
        use std::path::Prefix;
        match prefix.kind() {
            Prefix::Disk(letter) | Prefix::VerbatimDisk(letter) => {
                return Ok(format!("{}:", letter as char))
            }
            Prefix::UNC(_, share) | Prefix::VerbatimUNC(_, share) => {
                return share
                    .to_str()
                    .map(str::to_owned)
                    .ok_or(FreshError::InvalidInput);
            }
            _ => {}
        }
    }
    Err(FreshError::InvalidInput)
}

pub fn add_selected(app_dir: &Path, folder: &Path) -> Result<serde_json::Value, FreshError> {
    let root = folder.canonicalize().map_err(|_| FreshError::ScanFailed)?;
    let label = source_label(&root)?;
    // Reject a root containing the app directory before creating anything.
    // Resolve its existing ancestor (macOS can alias entries under /var).
    let mut ancestor = app_dir;
    let app_path = loop {
        match ancestor.canonicalize() {
            Ok(canonical) => {
                break canonical.join(
                    app_dir
                        .strip_prefix(ancestor)
                        .map_err(|_| FreshError::StoreUnavailable)?,
                )
            }
            Err(error) if error.kind() == ErrorKind::NotFound => {
                ancestor = ancestor.parent().ok_or(FreshError::StoreUnavailable)?;
            }
            Err(_) => return Err(FreshError::StoreUnavailable),
        }
    };
    if app_path.starts_with(&root) {
        return Err(FreshError::InvalidInput);
    }
    fs::create_dir_all(&app_path).map_err(|_| FreshError::StoreUnavailable)?;
    add_source(&app_path.join(CATALOG_FILE), &root, &label)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    #[test]
    fn empty_then_offline_read_does_not_touch_media_or_legacy() {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let base =
            std::env::temp_dir().join(format!("drive-fresh-ui-{}-{nonce}", std::process::id()));
        fs::create_dir(&base).unwrap();
        struct Cleanup(std::path::PathBuf);
        impl Drop for Cleanup {
            fn drop(&mut self) {
                let _ = fs::remove_dir_all(&self.0);
            }
        }
        let _cleanup = Cleanup(base.clone());
        let app = base.join("private");
        let media_dir = base.join("Sample Drive");
        fs::create_dir(&media_dir).unwrap();
        let movie = media_dir.join("Paper Moon.mkv");
        let episode = media_dir.join("North Star S01E02.mp4");
        fs::write(&movie, b"fake video").unwrap();
        fs::write(&episode, b"fake episode").unwrap();
        let legacy = base.join("catalog.db");
        fs::write(&legacy, b"legacy sentinel").unwrap();
        assert_eq!(browse(&app, "", 0, 50).unwrap()["hasStore"], false);
        assert_eq!(browse(&app, "", 0, 0), Err(FreshError::InvalidInput));
        assert!(!app.exists());
        assert_eq!(add_selected(&app, &base), Err(FreshError::InvalidInput));
        assert!(!app.exists());
        assert_eq!(add_selected(&app, &media_dir).unwrap()["files"], 2);
        assert_eq!(
            add_selected(&app, &media_dir),
            Err(FreshError::SourceExists)
        );
        let before = fs::read(app.join(CATALOG_FILE)).unwrap();
        assert_eq!(fs::read(movie).unwrap(), b"fake video");
        assert_eq!(fs::read(episode).unwrap(), b"fake episode");
        fs::rename(&media_dir, base.join("Offline")).unwrap();
        assert_eq!(
            browse(&app, "paper moon", 0, 50).unwrap()["rows"][0]["drive"],
            "Sample Drive"
        );
        assert_eq!(
            browse(&app, "north star", 0, 50).unwrap()["rows"][0]["kind"],
            "episode"
        );
        assert_eq!(fs::read(app.join(CATALOG_FILE)).unwrap(), before);
        assert_eq!(fs::read(legacy).unwrap(), b"legacy sentinel");
    }
}
