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
    fn duplicate_projection_has_bounded_limits_and_explicit_filters() {
        assert!(DuplicateBackupPage::new(1000, 1, " Aurum ", "OFFLINE-A", "Software").is_some_and(|page| page.title == "Aurum"));
        assert!(DuplicateBackupPage::new(1000, 25, "", "", "").is_some());
        assert!(DuplicateBackupPage::new(1000, 26, "", "", "").is_none());
        assert!(DuplicateBackupPage::new(0, 1, "áurum", "", "").is_none());
        assert!(DuplicateBackupPage::new(0, 1, "", "BAD\nDRIVE", "").is_none());
        assert!(DuplicateBackupPage::new(0, 1, "", "", "unknown").is_none());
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

/// Bounded developer rehearsal for saved ASCII titles and explicit categories.
pub struct DuplicateBackupPage {
    pub(crate) offset: u32,
    pub(crate) limit: u32,
    pub(crate) title: String,
    pub(crate) drive: String,
    pub(crate) category: String,
}

impl DuplicateBackupPage {
    pub fn new(offset: u32, limit: u32, title: &str, drive: &str, category: &str) -> Option<Self> {
        if !(1..=25).contains(&limit)
            || title.len() > 128 || !title.is_ascii() || title.bytes().any(|b| b.is_ascii_control())
            || drive.len() > 255 || drive.chars().any(char::is_control)
            || !matches!(category, "" | "Disc images" | "Games" | "Movies & videos" | "Other" | "Pictures" | "Software" | "TV shows")
        {
            return None;
        }
        Some(Self { offset, limit, title: title.trim().to_owned(), drive: drive.to_owned(), category: category.to_owned() })
    }
}

pub struct DuplicateBackupCopy {
    pub(crate) drive: String,
    pub(crate) relative_path: String,
    pub(crate) size_bytes: u64,
    pub(crate) resolution: String,
    pub(crate) quality: u32,
}

pub struct DuplicateBackupGroup {
    pub(crate) match_key: String,
    pub(crate) total_copies: u32,
    pub(crate) copies: Vec<DuplicateBackupCopy>,
}

pub struct DuplicateBackupResult {
    pub(crate) groups: Vec<DuplicateBackupGroup>,
    pub(crate) has_more: bool,
}

impl DuplicateBackupResult {
    pub fn json(&self) -> serde_json::Value {
        let groups = self.groups.iter().map(|group| {
            let copies = group.copies.iter().map(|row| serde_json::json!({
                "drive": row.drive, "relativePath": row.relative_path, "sizeBytes": row.size_bytes,
                "resolution": row.resolution, "quality": row.quality,
            })).collect::<Vec<_>>();
            serde_json::json!({
                "matchKey": group.match_key, "totalCopies": group.total_copies,
                "complete": copies.len() == group.total_copies as usize, "copies": copies,
            })
        }).collect::<Vec<_>>();
        serde_json::json!({ "groups": groups, "hasMore": self.has_more })
    }
}

pub trait DuplicateBackupReader {
    type Error;
    fn read_duplicates(&self, page: DuplicateBackupPage) -> Result<DuplicateBackupResult, Self::Error>;
}
