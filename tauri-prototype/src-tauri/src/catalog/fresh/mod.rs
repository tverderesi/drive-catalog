//! Fresh catalog workflow. The Tk backup adapter is not involved.
pub mod desktop;
mod media;
mod rescan;
mod sqlite;

use std::path::Path;

pub use self::sqlite::search;
pub use self::rescan::rescan_source;

pub fn add_source(db: &Path, folder: &Path, label: &str) -> Result<serde_json::Value, FreshError> {
    let label = checked_label(label)?;
    let root = folder.canonicalize().map_err(|_| FreshError::ScanFailed)?;
    let root_key = root.to_str().ok_or(FreshError::InvalidInput)?;
    let target = sqlite::catalog_path(db)?;
    if target.starts_with(&root) {
        return Err(FreshError::InvalidInput);
    }
    let videos = media::scan(&root)?;
    let id = sqlite::insert(&target, root_key, label, &videos)?;
    Ok(serde_json::json!({"sourceId": id, "files": videos.len()}))
}

#[derive(Debug, PartialEq, Eq)]
pub(super) struct ScannedVideo {
    relative_path: String,
    title: String,
    kind: &'static str,
    size: i64,
}

#[derive(Debug, PartialEq, Eq)]
pub enum FreshError {
    InvalidInput,
    ScanFailed,
    ScanLimit,
    StoreUnavailable,
    WrongCatalog,
    SourceExists,
    SourceNotFound,
    SourceUnavailable,
    SourceChanged,
    ScanCancelled,
}

impl FreshError {
    pub fn code(&self) -> &'static str {
        match self {
            Self::InvalidInput => "invalid_input",
            Self::ScanFailed => "scan_failed",
            Self::ScanLimit => "scan_limit",
            Self::StoreUnavailable => "store_unavailable",
            Self::WrongCatalog => "wrong_catalog",
            Self::SourceExists => "source_exists",
            Self::SourceNotFound => "source_not_found",
            Self::SourceUnavailable => "source_unavailable",
            Self::SourceChanged => "source_changed",
            Self::ScanCancelled => "scan_cancelled",
        }
    }
}

fn checked_label(label: &str) -> Result<&str, FreshError> {
    let trimmed = label.trim();
    if trimmed.is_empty() || trimmed.len() > 100 || trimmed.chars().any(char::is_control) {
        return Err(FreshError::InvalidInput);
    }
    Ok(trimmed)
}

fn is_video(path: &Path) -> bool {
    path.extension()
        .and_then(|ext| ext.to_str())
        .is_some_and(|ext| ["mkv", "mp4", "avi", "mov", "m4v", "webm"].iter().any(|kind| ext.eq_ignore_ascii_case(kind)))
}
