#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod catalog;
mod delivery;

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![delivery::read_fixture_catalog])
        .run(tauri::generate_context!())
        .expect("could not open the Drive Catalog prototype");
}
