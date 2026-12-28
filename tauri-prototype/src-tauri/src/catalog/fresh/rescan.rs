//! Refresh one already-saved source; never relink or enumerate other roots.
use std::path::Path;

use super::{media, sqlite, FreshError};

fn check_root(root: &Path) -> Result<(), FreshError> {
    // A missing or redirected root is unavailable, not a completed empty scan.
    let current = root.canonicalize().map_err(|_| FreshError::SourceUnavailable)?;
    if current != root || !current.is_dir() {
        return Err(FreshError::SourceUnavailable);
    }
    Ok(())
}

/// The cancellation callback receives the number of discovered videos. It
/// is polled during traversal and before the atomic commit; returning true
/// aborts without publishing partial rows. Commit is the terminal boundary.
pub fn rescan_source(
    db: &Path, source_id: i64, mut cancelled: impl FnMut(usize) -> bool,
) -> Result<serde_json::Value, FreshError> {
    if source_id <= 0 {
        return Err(FreshError::InvalidInput);
    }
    let target = sqlite::catalog_path(db)?;
    let saved = sqlite::read_source(&target, source_id)?;
    let root = Path::new(&saved.root);
    check_root(root)?;
    if target.starts_with(root) {
        return Err(FreshError::InvalidInput);
    }
    let videos = media::scan_with_cancel(root, &mut cancelled)?;
    check_root(root)?;
    sqlite::replace_source(&target, source_id, &saved, &videos, &mut cancelled)?;
    Ok(serde_json::json!({"sourceId": source_id, "files": videos.len()}))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::catalog::fresh::{add_source, search};
    use std::{fs, path::PathBuf, time::{SystemTime, UNIX_EPOCH}};

    struct Fixture {
        base: PathBuf,
        root: PathBuf,
        db: PathBuf,
        id: i64,
    }

    impl Fixture {
        fn new() -> Self {
            let nonce = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos();
            let base = std::env::temp_dir().join(format!("drive-rescan-{}-{nonce}", std::process::id()));
            fs::create_dir(&base).unwrap();
            let base = base.canonicalize().unwrap();
            let root = base.join("fictional drive");
            fs::create_dir(&root).unwrap();
            let db = base.join("test.sqlite3");
            fs::write(root.join("Old.mp4"), b"old").unwrap();
            let id = add_source(&db, &root, "Fixture").unwrap()["sourceId"].as_i64().unwrap();
            Self { base, root, db, id }
        }

        fn replace_media(&self) {
            fs::rename(self.root.join("Old.mp4"), self.base.join("Old.mp4")).unwrap();
            fs::write(self.root.join("New.mp4"), b"new").unwrap();
        }

        fn unchanged(&self, bytes: &[u8]) {
            assert_eq!(fs::read(&self.db).unwrap(), bytes);
            assert_eq!(search(&self.db, "", 0, 10).unwrap()["rows"][0]["title"], "Old");
            assert_eq!(fs::read(self.base.join("Old.mp4")).unwrap(), b"old");
            assert_eq!(fs::read(self.root.join("New.mp4")).unwrap(), b"new");
        }
    }

    impl Drop for Fixture {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.base);
        }
    }

    #[test]
    fn cancellation_after_discovery_preserves_prior_inventory() {
        let f = Fixture::new();
        let before = fs::read(&f.db).unwrap();
        f.replace_media();
        let mut discovered = 0;
        assert_eq!(rescan_source(&f.db, f.id, |count| {
            discovered = count;
            count > 0
        }), Err(FreshError::ScanCancelled));
        assert_eq!(discovered, 1);
        f.unchanged(&before);
        // A new invocation can safely retry and sees the same stable source.
        assert_eq!(rescan_source(&f.db, f.id, |_| false).unwrap()["sourceId"], f.id);
        assert_eq!(search(&f.db, "", 0, 10).unwrap()["rows"][0]["title"], "New");
    }

    #[test]
    fn cancellation_inside_replacement_rolls_back_deleted_and_inserted_rows() {
        let f = Fixture::new();
        let before = fs::read(&f.db).unwrap();
        f.replace_media();
        // Cancel at the final checkpoint in the adapter, after deletion and insertion.
        let saved = sqlite::read_source(&f.db, f.id).unwrap();
        let videos = media::scan(&f.root).unwrap();
        let mut polls = 0;
        assert_eq!(sqlite::replace_source(&f.db, f.id, &saved, &videos, &mut |_| {
            polls += 1;
            polls == 3
        }), Err(FreshError::ScanCancelled));
        assert_eq!(polls, 3);
        f.unchanged(&before);
    }

    #[test]
    fn concurrent_change_is_not_overwritten_by_a_stale_snapshot() {
        let f = Fixture::new();
        let stale = sqlite::read_source(&f.db, f.id).unwrap();
        let old_videos = media::scan(&f.root).unwrap();
        f.replace_media();
        rescan_source(&f.db, f.id, |_| false).unwrap();
        let current = fs::read(&f.db).unwrap();
        assert_eq!(sqlite::replace_source(&f.db, f.id, &stale, &old_videos, &mut |_| false),
            Err(FreshError::SourceChanged));
        assert_eq!(fs::read(&f.db).unwrap(), current);
        assert_eq!(search(&f.db, "", 0, 10).unwrap()["rows"][0]["title"], "New");
    }

    #[test]
    fn missing_root_and_empty_root_have_distinct_outcomes() {
        let f = Fixture::new();
        let before = fs::read(&f.db).unwrap();
        fs::rename(&f.root, f.base.join("offline")).unwrap();
        assert_eq!(rescan_source(&f.db, f.id, |_| false), Err(FreshError::SourceUnavailable));
        assert_eq!(fs::read(&f.db).unwrap(), before);
        assert_eq!(rescan_source(&f.db, f.id + 1, |_| false), Err(FreshError::SourceNotFound));
        fs::create_dir(&f.root).unwrap();
        assert_eq!(rescan_source(&f.db, f.id, |_| false).unwrap()["files"], 0);
        assert_eq!(search(&f.db, "", 0, 10).unwrap()["rows"], serde_json::json!([]));
        assert_eq!(rescan_source(&f.db, f.id, |_| false).unwrap()["sourceId"], f.id);
        assert_eq!(fs::read(f.base.join("offline/Old.mp4")).unwrap(), b"old");
    }

    #[cfg(unix)]
    #[test]
    fn redirected_root_is_rejected_without_reading_other_media() {
        let f = Fixture::new();
        let before = fs::read(&f.db).unwrap();
        let other = f.base.join("other");
        fs::rename(&f.root, &other).unwrap();
        std::os::unix::fs::symlink(&other, &f.root).unwrap();
        assert_eq!(rescan_source(&f.db, f.id, |_| false), Err(FreshError::SourceUnavailable));
        assert_eq!(fs::read(&f.db).unwrap(), before);
    }
}
