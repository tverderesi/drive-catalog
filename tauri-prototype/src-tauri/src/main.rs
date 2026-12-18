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
    if args.next().as_deref() == Some(std::ffi::OsStr::new("--inspect-tk-backup")) {
        if delivery::backup_cli::inspect(args).is_err() {
            eprintln!("Could not inspect the backup. Use --inspect-tk-backup PATH [OFFSET LIMIT [TITLE]].");
            std::process::exit(2);
        }
        return;
    }
    let builder = tauri::Builder::default();
    #[cfg(feature = "parity-capture")]
    let builder = builder.invoke_handler(tauri::generate_handler![delivery::read_fixture_catalog, delivery::read_fixture_organized_inventory, parity_visual_ready]);
    #[cfg(not(feature = "parity-capture"))]
    let builder = builder.invoke_handler(tauri::generate_handler![delivery::read_fixture_catalog, delivery::read_fixture_organized_inventory]);
    builder.run(tauri::generate_context!()).expect("could not open the Drive Catalog prototype");
}
