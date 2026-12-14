use std::{ffi::OsString, io, path::PathBuf};

use crate::catalog::{backup::{BackupReader, Page}, sqlite_compat::SqliteBackup};

pub fn inspect(args: impl Iterator<Item = OsString>) -> Result<(), ()> {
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
    let page = Page::new(offset, limit, &query).ok_or(())?;
    let rows = SqliteBackup(&path).read(page).map_err(|_| ())?;
    let output = rows.iter().map(|row| row.json()).collect::<Vec<_>>();
    serde_json::to_writer(io::stdout().lock(), &output).map_err(|_| ())
}
