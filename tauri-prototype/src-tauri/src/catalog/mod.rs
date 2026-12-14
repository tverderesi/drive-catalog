//! Embedded prototype inventory and isolated backup read contract.
pub fn read_fixture() -> Result<serde_json::Value, &'static str> {
    serde_json::from_str(include_str!("../../../fixtures/catalog.json"))
        .map_err(|_| "invalid_fixture")
}

#[cfg(test)]
mod tests {
    #[test]
    fn sample_contract_excludes_path_and_write_data() {
        let data = super::read_fixture().unwrap();
        let rows = data.as_array().unwrap();
        assert_eq!(rows.len(), 8);
        for row in rows {
            let row = row.as_object().unwrap();
            assert_eq!(row.len(), if row.contains_key("episodes") { 8 } else { 7 });
            if let Some(episodes) = row.get("episodes") {
                for episode in episodes.as_array().unwrap() {
                    assert!(episode.get("path").is_none());
                    assert!(episode.get("credentials").is_none());
                }
            }
            assert!(!row.contains_key("path"));
            assert!(!row.contains_key("credentials"));
        }
    }
}

pub mod backup;
pub mod sqlite_compat;
