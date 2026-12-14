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
}
