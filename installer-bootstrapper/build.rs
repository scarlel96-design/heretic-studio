use sha2::{Digest, Sha256};
use std::env;
use std::fs;
use std::path::PathBuf;

fn main() {
    println!("cargo:rerun-if-env-changed=HERETIC_EMBED_NSIS_PATH");

    let pkg_version = env!("CARGO_PKG_VERSION");
    let manifest_dir = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap());
    let default_nsis = manifest_dir
        .parent()
        .unwrap()
        .join("src-tauri")
        .join("target")
        .join("release")
        .join("bundle")
        .join("nsis")
        .join(format!("Heretic Studio_{pkg_version}_x64-setup.exe"));

    let nsis_path = env::var("HERETIC_EMBED_NSIS_PATH")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .map(PathBuf::from)
        .unwrap_or(default_nsis);

    let out_dir = PathBuf::from(env::var("OUT_DIR").unwrap());
    let generated = out_dir.join("embedded_nsis.rs");

    if nsis_path.is_file() {
        println!("cargo:rerun-if-changed={}", nsis_path.display());
        let bytes = fs::read(&nsis_path).expect("failed to read NSIS payload for embedding");
        let digest = hex::encode(Sha256::digest(&bytes));
        let abs = fs::canonicalize(&nsis_path).unwrap_or(nsis_path);
        // Strip Windows \\?\ extended prefix if present so include_bytes! stays clean
        let path_str = abs.to_string_lossy().replace("\\\\?\\", "").replace('\\', "/");
        let code = format!(
            "pub const EMBEDDED_NSIS_BYTES: &[u8] = include_bytes!(r#\"{path_str}\"#);\n\
             pub const EMBEDDED_NSIS_SHA256: &str = \"{digest}\";\n"
        );
        fs::write(&generated, code).expect("failed to write embedded_nsis.rs");
    } else {
        let code = "pub const EMBEDDED_NSIS_BYTES: &[u8] = &[];\n\
                    pub const EMBEDDED_NSIS_SHA256: &str = \"\";\n";
        fs::write(&generated, code).expect("failed to write stub embedded_nsis.rs");
    }

    tauri_build::build();
}
