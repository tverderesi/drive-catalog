//! Application contract for a small title-and-drive backup projection.

pub struct Page {
    pub(crate) offset: u32,
    pub(crate) limit: u32,
    pub(crate) search: String,
}

impl Page {
    pub fn new(offset: u32, limit: u32, search: &str) -> Option<Self> {
        if offset > 2000 || !(1..=100).contains(&limit) || search.len() > 128 {
            return None;
        }
        Some(Self { offset, limit, search: search.trim().to_owned() })
    }
}

#[derive(Debug, PartialEq, Eq)]
pub struct CatalogSummary {
    pub(crate) drive: String,
    pub(crate) bytes: u64,
    pub(crate) title: Option<String>,
}

impl CatalogSummary {
    pub fn json(&self) -> serde_json::Value {
        serde_json::json!({ "drive": self.drive, "bytes": self.bytes, "title": self.title })
    }
}

pub trait BackupReader {
    type Error;
    fn read(&self, page: Page) -> Result<Vec<CatalogSummary>, Self::Error>;
}

/// Rehearsal for files whose Category and Title were explicitly saved in Tk.
/// This is not a replacement for Tk's path/metadata-wide Organized search.
pub struct OrganizedTitlePage(pub(crate) Page);

impl OrganizedTitlePage {
    pub fn new(offset: u32, limit: u32, title: &str) -> Option<Self> {
        if title.trim().is_empty() || !title.is_ascii() || title.bytes().any(|b| b.is_ascii_control()) {
            return None;
        }
        Page::new(offset, limit, title).map(Self)
    }
}

pub struct OrganizedBackupRow {
    pub(crate) drive: String,
    pub(crate) relative_path: String,
    pub(crate) size_bytes: u64,
    pub(crate) category: String,
    pub(crate) resolution: String,
}

impl OrganizedBackupRow {
    pub fn json(&self) -> serde_json::Value {
        serde_json::json!({
            "drive": self.drive, "relativePath": self.relative_path, "sizeBytes": self.size_bytes,
            "category": self.category, "resolution": self.resolution,
        })
    }
}

pub trait OrganizedBackupReader {
    type Error;
    fn read_organized(&self, page: OrganizedTitlePage) -> Result<Vec<OrganizedBackupRow>, Self::Error>;
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_unbounded_requests() {
        assert!(Page::new(2001, 1, "").is_none());
        assert!(Page::new(0, 0, "").is_none());
        assert!(Page::new(0, 101, "").is_none());
        assert!(Page::new(0, 1, &"x".repeat(129)).is_none());
        assert!(Page::new(2000, 100, "").is_some());
    }
    #[test]
    fn organized_projection_requires_a_bounded_nonempty_ascii_title() {
        assert!(OrganizedTitlePage::new(0, 1, "Aurum").is_some());
        assert!(OrganizedTitlePage::new(0, 1, "  ").is_none());
        assert!(OrganizedTitlePage::new(0, 1, "aurum\0").is_none());
        assert!(OrganizedTitlePage::new(0, 1, "filmé").is_none());
        assert!(OrganizedTitlePage::new(0, 101, "Aurum").is_none());
    }

}
