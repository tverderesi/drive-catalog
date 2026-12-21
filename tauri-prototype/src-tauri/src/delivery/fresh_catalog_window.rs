//! The WebView supplies search parameters, never an on-disk path.
use std::{path::PathBuf, sync::Mutex};

use serde_json::Value;
use tauri::{AppHandle, Manager, WebviewWindow};
use tauri_plugin_dialog::DialogExt;

use crate::catalog::fresh::desktop;

#[derive(Default)]
pub struct Picker(Mutex<()>);

fn app_dir(app: &AppHandle) -> Result<PathBuf, &'static str> {
    app.path()
        .app_local_data_dir()
        .map_err(|_| "store_unavailable")
}

#[tauri::command]
pub async fn browse_fresh_catalog(
    app: AppHandle,
    query: String,
    offset: u32,
) -> Result<Value, &'static str> {
    let dir = app_dir(&app)?;
    tauri::async_runtime::spawn_blocking(move || {
        desktop::browse(&dir, &query, offset, 50).map_err(|e| e.code())
    })
    .await
    .map_err(|_| "store_unavailable")?
}

#[tauri::command]
pub async fn choose_and_scan_fresh_catalog(
    window: WebviewWindow,
) -> Result<Option<Value>, &'static str> {
    let app = window.app_handle().clone();
    let dir = app_dir(&app)?;
    tauri::async_runtime::spawn_blocking(move || {
        let picker = app.state::<Picker>();
        let _active = picker.0.try_lock().map_err(|_| "scan_busy")?;
        let folder = app
            .dialog()
            .file()
            .set_parent(&window)
            .set_can_create_directories(false)
            .blocking_pick_folder();
        let Some(folder) = folder else {
            return Ok(None);
        };
        let folder = folder.into_path().map_err(|_| "invalid_input")?;
        desktop::add_selected(&dir, &folder)
            .map(Some)
            .map_err(|e| e.code())
    })
    .await
    .map_err(|_| "scan_failed")?
}
