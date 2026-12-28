use std::{fs, path::Path};

use super::{is_video, FreshError, ScannedVideo};

const MAX_ENTRIES: usize = 100_000;
const MAX_DEPTH: usize = 64;

fn separator(c: char) -> bool {
    matches!(c, '.' | '_' | '-' | ' ')
}

/// Recognize only an explicit, token-delimited SxxExx marker with a show name.
/// Keep all following release/episode tags out of the inferred show title.
fn classify(stem: &str) -> (String, &'static str) {
    let bytes = stem.as_bytes();
    for (offset, marker) in bytes.windows(6).enumerate().skip(1) {
        if matches!(marker[0], b'S' | b's')
            && marker[1..3].iter().all(u8::is_ascii_digit)
            && matches!(marker[3], b'E' | b'e')
            && marker[4..6].iter().all(u8::is_ascii_digit)
            && separator(char::from(bytes[offset - 1]))
            && bytes.get(offset + 6).is_none_or(|next| separator(char::from(*next)))
        {
            let prefix = stem[..offset].trim_end_matches(separator);
            if !prefix.is_empty() {
                return (prefix.replace(['.', '_'], " "), "episode");
            }
        }
    }
    (stem.replace(['.', '_'], " "), "video")
}

pub(super) fn scan(root: &Path) -> Result<Vec<ScannedVideo>, FreshError> {
    scan_with_cancel(root, &mut |_| false)
}

pub(super) fn scan_with_cancel(
    root: &Path, cancelled: &mut impl FnMut(usize) -> bool,
) -> Result<Vec<ScannedVideo>, FreshError> {
    fn visit(
        root: &Path, at: &Path, depth: usize, seen: &mut usize, videos: &mut Vec<ScannedVideo>,
        cancelled: &mut impl FnMut(usize) -> bool,
    ) -> Result<(), FreshError> {
        if cancelled(videos.len()) {
            return Err(FreshError::ScanCancelled);
        }
        if depth > MAX_DEPTH {
            return Err(FreshError::ScanLimit);
        }
        let entries = fs::read_dir(at).map_err(|_| FreshError::ScanFailed)?;
        for entry in entries {
            if cancelled(videos.len()) {
                return Err(FreshError::ScanCancelled);
            }
            let entry = entry.map_err(|_| FreshError::ScanFailed)?;
            *seen += 1;
            if *seen > MAX_ENTRIES {
                return Err(FreshError::ScanLimit);
            }
            let ty = entry.file_type().map_err(|_| FreshError::ScanFailed)?;
            let path = entry.path();
            #[cfg(windows)]
            {
                use std::os::windows::fs::MetadataExt;
                const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x400;
                if entry.metadata().map_err(|_| FreshError::ScanFailed)?.file_attributes()
                    & FILE_ATTRIBUTE_REPARSE_POINT != 0
                {
                    continue;
                }
            }
            if ty.is_dir() {
                visit(root, &path, depth + 1, seen, videos, cancelled)?;
            } else if ty.is_file() && is_video(&path) {
                let relative = path.strip_prefix(root).map_err(|_| FreshError::ScanFailed)?;
                let path_parts = relative.components()
                    .map(|part| part.as_os_str().to_str().ok_or(FreshError::ScanFailed))
                    .collect::<Result<Vec<_>, _>>()?;
                if path_parts.iter().any(|part| part.contains('\\') || part.chars().any(char::is_control)) {
                    return Err(FreshError::ScanFailed);
                }
                let stem = relative.file_stem().and_then(|stem| stem.to_str()).ok_or(FreshError::ScanFailed)?;
                let (title, kind) = classify(stem);
                let metadata = fs::symlink_metadata(&path).map_err(|_| FreshError::ScanFailed)?;
                if !metadata.is_file() {
                    return Err(FreshError::ScanFailed);
                }
                videos.push(ScannedVideo { relative_path: path_parts.join("/"), title, kind, size: i64::try_from(metadata.len()).map_err(|_| FreshError::ScanLimit)? });
            }
        }
        Ok(())
    }

    let mut videos = Vec::new();
    visit(root, root, 0, &mut 0, &mut videos, cancelled)?;
    if cancelled(videos.len()) {
        return Err(FreshError::ScanCancelled);
    }
    Ok(videos)
}

#[cfg(test)]
mod tests {
    use super::classify;

    #[test]
    fn guesses_titles_without_turning_release_labels_into_shows() {
        assert_eq!(classify("Fictional.Show_s01e02-extra"), ("Fictional Show".into(), "episode"));
        assert_eq!(classify("Árvore S01E02"), ("Árvore".into(), "episode"));
        assert_eq!(classify("File S01E021"), ("File S01E021".into(), "video"));
        assert_eq!(classify("S01E02"), ("S01E02".into(), "video"));
    }
}
