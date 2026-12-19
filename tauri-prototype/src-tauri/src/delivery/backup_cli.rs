use std::{ffi::OsString, io, path::PathBuf};

use crate::catalog::{backup::{BackupReader, DuplicateBackupPage, DuplicateBackupReader, OrganizedBackupReader, OrganizedTitlePage, Page}, sqlite_compat::SqliteBackup};

pub fn inspect(args: impl Iterator<Item = OsString>, organized: bool) -> Result<(), ()> {
    let mut args = args.collect::<Vec<_>>().into_iter();
    let path = PathBuf::from(args.next().ok_or(())?);
    let (offset, limit, query) = if let Some(offset) = args.next() {
        let parse = |value: OsString| value.into_string().map_err(|_| ())?.parse::<u32>().map_err(|_| ());
        let limit = args.next().ok_or(())?;
        let query = args.next().unwrap_or_default().into_string().map_err(|_| ())?;
        (parse(offset)?, parse(limit)?, query)
    } else {
        (0, 25, String::new())
    };
    if args.next().is_some() {
        return Err(());
    }
    let reader = SqliteBackup(&path);
    let output = if organized {
        let page = OrganizedTitlePage::new(offset, limit, &query).ok_or(())?;
        reader.read_organized(page).map_err(|_| ())?.iter().map(|row| row.json()).collect::<Vec<_>>()
    } else {
        let page = Page::new(offset, limit, &query).ok_or(())?;
        reader.read(page).map_err(|_| ())?.iter().map(|row| row.json()).collect::<Vec<_>>()
    };
    serde_json::to_writer(io::stdout().lock(), &output).map_err(|_| ())
}

pub fn inspect_duplicates(args: impl Iterator<Item = OsString>) -> Result<(), ()> {
    let mut args = args;
    let path = PathBuf::from(args.next().ok_or(())?);
    let mut text = || args.next().ok_or(())?.into_string().map_err(|_| ());
    let offset = text()?.parse::<u32>().map_err(|_| ())?;
    let limit = text()?.parse::<u32>().map_err(|_| ())?;
    let title = text()?;
    let drive = text()?;
    let category = text()?;
    if args.next().is_some() {
        return Err(());
    }
    let page = DuplicateBackupPage::new(offset, limit, &title, &drive, &category).ok_or(())?;
    let report = SqliteBackup(&path).read_duplicates(page).map_err(|_| ())?;
    serde_json::to_writer(io::stdout().lock(), &report.json()).map_err(|_| ())
}
