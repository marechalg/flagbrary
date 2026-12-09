use rand::Rng;
use std::{
    fs,
    io,
    path::{Path, PathBuf},
};

// Weighted rarity definition used for rolling.
#[derive(Debug, Clone, Copy)]
pub struct Rarity {
    pub name: &'static str,
    pub rate: f32,
}

pub const RARITIES: [Rarity; 4] = [
    Rarity {
        name: "common",
        rate: 60.0,
    },
    Rarity {
        name: "rare",
        rate: 24.0,
    },
    Rarity {
        name: "epic",
        rate: 9.6,
    },
    Rarity {
        name: "legendary",
        rate: 6.4,
    },
];

pub fn roll_rarity() -> &'static Rarity {
    let mut rng = rand::rng();
    let roll = rng.random_range(0.0..100.0_f32);

    let mut cumulative = 0.0;
    for rarity in &RARITIES {
        cumulative += rarity.rate;
        if roll < cumulative {
            return rarity;
        }
    }

    &RARITIES[RARITIES.len() - 1]
}

// Root directory containing rarity subfolders (common/rare/epic/legendary).
// Uses FLAGBRARY_ROOT when set (useful in containers), otherwise the compile-time project dir.
pub fn flags_root_dir() -> PathBuf {
    let base = std::env::var_os("FLAGBRARY_ROOT")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from(env!("CARGO_MANIFEST_DIR")));
    base.join("flags")
}

// List flag image filenames in a rarity folder, sorted for deterministic behavior.
// Supports .png and .webp.
pub fn list_flag_files_for_rarity(rarity_name: &str, root: &Path) -> io::Result<Vec<String>> {
    let dir = root.join(rarity_name);
    let mut names: Vec<String> = fs::read_dir(&dir)?
        .filter_map(Result::ok)
        .filter(|entry| entry.file_type().map(|k| k.is_file()).unwrap_or(false))
        .map(|entry| entry.file_name().to_string_lossy().into_owned())
        .filter(|name| name.ends_with(".png") || name.ends_with(".webp"))
        .collect();
    names.sort();
    Ok(names)
}

// Find a flag image by code (e.g. "en") across rarities; returns (rarity, full_path).
// Supports .png and .webp to match available assets.
pub fn find_flag_png_by_code(code: &str, root: &Path) -> io::Result<Option<(String, PathBuf)>> {
    for rarity in &RARITIES {
        for ext in ["png", "webp"] {
            let path = root.join(rarity.name).join(format!("{code}.{ext}"));
            if path.is_file() {
                return Ok(Some((rarity.name.to_string(), path)));
            }
        }
    }
    Ok(None)
}

// Read a flag image by code; returns (rarity, bytes) if present.
pub fn read_flag_png_by_code(code: &str, root: &Path) -> io::Result<Option<(String, Vec<u8>)>> {
    match find_flag_png_by_code(code, root)? {
        Some((rarity, path)) => {
            let bytes = fs::read(path)?;
            Ok(Some((rarity, bytes)))
        }
        None => Ok(None),
    }
}

// Roll a rarity, then pick a random flag file from that rarity folder.
pub fn roll_flag(root: &Path) -> io::Result<(String, String)> {
    let rarity = roll_rarity();
    let names = list_flag_files_for_rarity(rarity.name, root)?;
    if names.is_empty() {
        return Err(io::Error::new(
            io::ErrorKind::NotFound,
            format!("no flags found for rarity {}", rarity.name),
        ));
    }
    let mut rng = rand::rng();
    let idx = rng.random_range(0..names.len());
    Ok((rarity.name.to_string(), names[idx].clone()))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    use std::path::PathBuf;

    fn temp_flags_dir() -> PathBuf {
        let base = std::env::temp_dir().join(format!(
            "flagbrary_test_{}_{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        fs::create_dir_all(base.join("common")).unwrap();
        fs::create_dir_all(base.join("rare")).unwrap();
        fs::create_dir_all(base.join("epic")).unwrap();
        fs::create_dir_all(base.join("legendary")).unwrap();
        fs::write(base.join("common").join("en.png"), b"png-bytes-en").unwrap();
        fs::write(base.join("rare").join("bd.png"), b"png-bytes-bd").unwrap();
        base
    }

    #[test]
    fn find_flag_png_by_code_returns_rarity_and_path() {
        let root = temp_flags_dir();
        let found = find_flag_png_by_code("en", &root).unwrap();
        assert!(found.is_some(), "expected to find en.png in test fixtures");
        let (rarity, path) = found.unwrap();
        assert_eq!(rarity, "common");
        assert!(path.ends_with(PathBuf::from("common").join("en.png")));
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn find_flag_png_by_code_returns_none_if_missing() {
        let root = temp_flags_dir();
        let found = find_flag_png_by_code("zz", &root).unwrap();
        assert!(found.is_none());
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn read_flag_png_by_code_returns_bytes() {
        let root = temp_flags_dir();
        let got = read_flag_png_by_code("bd", &root).unwrap().unwrap();
        assert_eq!(got.0, "rare");
        assert_eq!(got.1, b"png-bytes-bd".to_vec());
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn list_flag_files_for_rarity_sorted() {
        let root = temp_flags_dir();
        let files = list_flag_files_for_rarity("common", &root).unwrap();
        assert_eq!(files, vec!["en.png".to_string()]);
        let _ = fs::remove_dir_all(root);
    }
}
