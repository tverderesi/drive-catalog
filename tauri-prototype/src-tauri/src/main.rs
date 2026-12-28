#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod catalog;
mod delivery;

#[cfg(feature = "parity-capture")]
#[tauri::command]
fn parity_visual_ready() {
    use std::io::Write;
    println!("DRIVE_CATALOG_NATIVE_FRAME_READY");
    let _ = std::io::stdout().flush();
}

fn main() {
    let mut args = std::env::args_os().skip(1);
    let organized = match args.next().as_deref().and_then(|value| value.to_str()) {
        Some(command @ ("--scan-fresh-catalog" | "--search-fresh-catalog")) => {
            if let Err(code) = delivery::fresh_catalog_cli::run(args, command == "--scan-fresh-catalog") {
                eprintln!("Fresh catalog request failed: {code}");
                std::process::exit(2);
            }
            return;
        }
        Some("--rescan-fresh-catalog") => {
            if let Err(code) = delivery::fresh_catalog_cli::run_rescan(args) {
                eprintln!("Fresh catalog request failed: {code}");
                std::process::exit(2);
            }
            return;
        }
        Some("--inspect-tk-duplicate-backup") => {
            if delivery::backup_cli::inspect_duplicates(args).is_err() {
                eprintln!("Could not inspect the backup. Use --inspect-tk-duplicate-backup PATH GROUP_OFFSET GROUP_LIMIT TITLE DRIVE CATEGORY.");
                std::process::exit(2);
            }
            return;
        }
        Some("--inspect-tk-backup") => Some(false),
        Some("--inspect-tk-organized-backup") => Some(true),
        _ => None,
    };
    if let Some(organized) = organized {
        if delivery::backup_cli::inspect(args, organized).is_err() {
            if organized {
                eprintln!("Could not inspect the backup. Use --inspect-tk-organized-backup PATH OFFSET LIMIT TITLE.");
            } else {
                eprintln!("Could not inspect the backup. Use --inspect-tk-backup PATH [OFFSET LIMIT [TITLE]].");
            }
            std::process::exit(2);
        }
        return;
    }
    let builder = tauri::Builder::default()
        .manage(delivery::fresh_catalog_window::Picker::default())
        .plugin(tauri_plugin_dialog::init());
    #[cfg(feature = "parity-capture")]
    let builder = builder.invoke_handler(tauri::generate_handler![delivery::read_fixture_catalog, delivery::read_fixture_organized_inventory, delivery::read_fixture_duplicate_inventory, parity_visual_ready]);
    #[cfg(not(feature = "parity-capture"))]
    let builder = builder.invoke_handler(tauri::generate_handler![delivery::fresh_catalog_window::browse_fresh_catalog, delivery::fresh_catalog_window::choose_and_scan_fresh_catalog]);
    builder.run(tauri::generate_context!()).expect("could not open the Drive Catalog prototype");
}
