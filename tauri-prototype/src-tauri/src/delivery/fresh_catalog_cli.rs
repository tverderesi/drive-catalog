use std::{ffi::OsString, io, path::PathBuf};

use crate::catalog::fresh::{self, FreshError};

pub fn run(mut args: impl Iterator<Item = OsString>, add: bool) -> Result<(), &'static str> {
    let db = PathBuf::from(args.next().ok_or("invalid_input")?);
    let output = if add {
        let root = PathBuf::from(args.next().ok_or("invalid_input")?);
        let label = args.next().and_then(|label| label.into_string().ok()).ok_or("invalid_input")?;
        if args.next().is_some() {
            return Err("invalid_input");
        }
        fresh::add_source(&db, &root, &label)
    } else {
        let mut text = || args.next().and_then(|arg| arg.into_string().ok()).ok_or("invalid_input");
        let query = text()?;
        let offset = text()?.parse().map_err(|_| "invalid_input")?;
        let limit = text()?.parse().map_err(|_| "invalid_input")?;
        if args.next().is_some() {
            return Err("invalid_input");
        }
        fresh::search(&db, &query, offset, limit)
    }.map_err(|error| error.code())?;
    serde_json::to_writer(io::stdout().lock(), &output).map_err(|_| FreshError::StoreUnavailable.code())
}

/// Developer rehearsal only. The source ID refers to a saved root, never a caller-supplied path.
pub fn run_rescan(mut args: impl Iterator<Item = OsString>) -> Result<(), &'static str> {
    let db = PathBuf::from(args.next().ok_or("invalid_input")?);
    let id = args.next().and_then(|value| value.into_string().ok())
        .ok_or("invalid_input")?.parse().map_err(|_| "invalid_input")?;
    if args.next().is_some() {
        return Err("invalid_input");
    }
    let output = fresh::rescan_source(&db, id, |_| false).map_err(|error| error.code())?;
    serde_json::to_writer(io::stdout().lock(), &output).map_err(|_| FreshError::StoreUnavailable.code())
}
