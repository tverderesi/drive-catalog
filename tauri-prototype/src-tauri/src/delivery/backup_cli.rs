use std::{ffi::OsString, io, path::PathBuf};

use crate::catalog::{backup::{BackupReader, OrganizedBackupReader, OrganizedTitlePage, Page}, sqlite_compat::SqliteBackup};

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
