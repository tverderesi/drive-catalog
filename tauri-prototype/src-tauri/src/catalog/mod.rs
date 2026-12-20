//! Embedded prototype inventory and isolated backup read contract.
pub fn read_fixture() -> Result<serde_json::Value, &'static str> {
    serde_json::from_str(include_str!("../../../fixtures/catalog.json"))
        .map_err(|_| "invalid_fixture")
}

/// Fictional saved file rows; this command does not open a catalog or resolve mounts.
pub fn read_organized_fixture() -> Result<serde_json::Value, &'static str> {
    serde_json::from_str(include_str!("../../../fixtures/organized-inventory.json"))
        .map_err(|_| "invalid_fixture")
}

pub fn read_duplicate_fixture() -> Result<serde_json::Value, &'static str> {
    serde_json::from_str(include_str!("../../../fixtures/duplicate-inventory.json"))
        .map_err(|_| "invalid_fixture")
}

#[cfg(test)]
mod tests {
    #[test]
    fn duplicate_fixture_contains_only_fictional_local_rows() {
        let fixture = super::read_duplicate_fixture().unwrap();
        let rows = fixture.as_array().unwrap();
        assert_eq!(rows.len(), 9);
        for row in rows {
            assert_eq!(row.as_object().unwrap().len(), 7);
            let path = row["relativePath"].as_str().unwrap();
            assert!(!path.contains(':') && !path.contains('\\'));
            assert!(path.split('/').all(|part| !matches!(part, "" | "." | "..")));
            assert!(row["matchKey"].as_str().is_some());
        }
    }

    #[test]
    fn organized_fixture_contains_only_synthetic_relative_file_rows() {
        let fixture = super::read_organized_fixture().unwrap();
        let rows = fixture.as_array().unwrap();
        assert_eq!(rows.len(), 8);
        for row in rows {
            assert_eq!(row.as_object().unwrap().len(), 5);
            let path = row["relativePath"].as_str().unwrap();
            assert!(!path.contains(':') && !path.contains('\\'));
            assert!(path.split('/').all(|part| !matches!(part, "" | "." | "..")));
            assert!(row["sizeBytes"].as_u64().is_some());
        }
    }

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
pub mod fresh;
