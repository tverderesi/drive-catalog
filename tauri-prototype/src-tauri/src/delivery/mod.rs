#[tauri::command]
pub fn read_fixture_catalog() -> Result<serde_json::Value, &'static str> {
    crate::catalog::read_fixture()
}

pub mod backup_cli;
