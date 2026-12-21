pub mod fresh_catalog_window;
#[tauri::command]
pub fn read_fixture_catalog() -> Result<serde_json::Value, &'static str> {
    crate::catalog::read_fixture()
}

pub mod backup_cli;
pub mod fresh_catalog_cli;

#[tauri::command]
pub fn read_fixture_organized_inventory() -> Result<serde_json::Value, &'static str> {
    crate::catalog::read_organized_fixture()
}

#[tauri::command]
pub fn read_fixture_duplicate_inventory() -> Result<serde_json::Value, &'static str> {
    crate::catalog::read_duplicate_fixture()
}
