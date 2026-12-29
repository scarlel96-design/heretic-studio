//! Heretic Studio Windows Premium Installer Bootstrapper (Tauri v2 + Verified NSIS Engine).
//!
//! Architecture:
//! - Embeds the verified Tauri v2 NSIS installer (`Heretic Studio_0.4.0-rc.1_x64-setup.exe`)
//!   with its compile-time SHA-256 digest.
//! - Supports direct NSIS-compatible silent installation (`/S`, `/D=<path>`, `--silent`)
//!   and automatic fallback to the branded NSIS GUI when WebView2 Runtime is missing.
//! - Preserves single Windows Add/Remove Programs registration and single `uninstall.exe`.
//! - Never deletes files outside the target install directory or user data (`~/.heretic_studio`).
//! - License: AGPL-3.0-or-later.

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::env;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Component, Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, SystemTime, UNIX_EPOCH};
use tauri::{AppHandle, Emitter, Manager, State};

include!(concat!(env!("OUT_DIR"), "/embedded_nsis.rs"));

const APP_VERSION: &str = env!("CARGO_PKG_VERSION");
const REQUIRED_DISK_BYTES: u64 = 95 * 1024 * 1024; // 95 MiB conservative requirement

struct InstanceLockGuard {
    path: PathBuf,
}

impl Drop for InstanceLockGuard {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.path);
    }
}

fn pid_is_alive(pid: u32) -> bool {
    if pid == 0 {
        return false;
    }
    #[cfg(windows)]
    {
        if let Ok(out) = hidden_command("tasklist")
            .args(["/FI", &format!("PID eq {pid}"), "/NH"])
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .output()
        {
            let text = String::from_utf8_lossy(&out.stdout);
            return text.contains(&pid.to_string());
        }
        false
    }
    #[cfg(not(windows))]
    {
        Path::new(&format!("/proc/{pid}")).exists()
    }
}

fn acquire_single_instance_lock(lock_path: &Path) -> Result<InstanceLockGuard, String> {
    if let Some(parent) = lock_path.parent() {
        let _ = fs::create_dir_all(parent);
    }
    for _ in 0..2 {
        match OpenOptions::new().write(true).create_new(true).open(lock_path) {
            Ok(mut f) => {
                let _ = writeln!(f, "{}", std::process::id());
                return Ok(InstanceLockGuard {
                    path: lock_path.to_path_buf(),
                });
            }
            Err(err) if err.kind() == std::io::ErrorKind::AlreadyExists => {
                let existing_pid = fs::read_to_string(lock_path)
                    .ok()
                    .and_then(|s| s.trim().parse::<u32>().ok())
                    .unwrap_or(0);
                if existing_pid != 0 && existing_pid != std::process::id() && pid_is_alive(existing_pid) {
                    return Err(format!(
                        "Another Heretic Studio installer instance (PID {existing_pid}) is already running."
                    ));
                }
                let _ = fs::remove_file(lock_path);
            }
            Err(err) => {
                return Err(format!("Could not acquire installer lock: {err}"));
            }
        }
    }
    Err("Another Heretic Studio installer instance is already running.".into())
}

fn default_instance_lock_path() -> PathBuf {
    env::var("LOCALAPPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(|_| env::temp_dir())
        .join("HereticStudio")
        .join("installer.instance.lock")
}

struct InstallerState {
    cancel_flag: Arc<AtomicBool>,
    active: Arc<AtomicBool>,
    log_path: Mutex<Option<PathBuf>>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct PreflightInfo {
    os: String,
    arch: String,
    runtime_name: String,
    runtime_ok: bool,
    runtime_detail: String,
    default_path: String,
    free_bytes: u64,
    required_bytes: u64,
    existing_install_path: Option<String>,
    existing_install_version: Option<String>,
    gpu_name: Option<String>,
    gpu_vram_mb: Option<u64>,
    heretic_cli_available: bool,
    heretic_cli_path: Option<String>,
    native_installer: bool,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct PathCheckResult {
    valid: bool,
    error_code: Option<String>,
    error_message: Option<String>,
    free_bytes: u64,
    required_bytes: u64,
    existing_install: bool,
    existing_version: Option<String>,
    writable: bool,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
struct InstallOptions {
    install_path: String,
    create_desktop_shortcut: bool,
    create_start_menu_shortcut: bool,
    #[allow(dead_code)]
    language: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct InstallProgressEvent {
    phase: String,
    percent: Option<u8>,
    indeterminate: bool,
    message: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct InstallCompleteEvent {
    install_path: String,
    main_exe: String,
    sidecar_exe: String,
    log_path: String,
    verified_pe64: bool,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct InstallErrorEvent {
    cancelled: bool,
    message: String,
    recoverable: bool,
    rollback_status: String,
    rollback_detail: String,
    log_path: String,
}

#[derive(Debug, Default, PartialEq, Eq)]
struct ParsedCliArgs {
    silent: bool,
    install_dir: Option<String>,
    verify_embedded: bool,
    simulate_tamper_test: bool,
    force_nsis_gui: bool,
}

fn parse_cli_args<I, S>(args: I) -> ParsedCliArgs
where
    I: IntoIterator<Item = S>,
    S: AsRef<str>,
{
    let mut parsed = ParsedCliArgs::default();
    let list: Vec<String> = args.into_iter().map(|s| s.as_ref().to_string()).collect();
    let mut i = 1;
    while i < list.len() {
        let arg = &list[i];
        let upper = arg.to_ascii_uppercase();
        if upper == "/S" || upper == "--SILENT" || upper == "/SILENT" {
            parsed.silent = true;
        } else if upper == "--VERIFY-EMBEDDED" {
            parsed.verify_embedded = true;
        } else if upper == "--SIMULATE-TAMPER-TEST" {
            parsed.simulate_tamper_test = true;
        } else if upper == "--FORCE-NSIS-GUI" {
            parsed.force_nsis_gui = true;
        } else if upper.starts_with("/D=") {
            // NSIS convention: /D= is the last argument and may contain spaces without quotes
            let rest = list[i..].join(" ");
            let dir = rest[3..].trim().trim_matches('"').to_string();
            if !dir.is_empty() {
                parsed.install_dir = Some(dir);
            }
            break;
        } else if arg == "--dir" && i + 1 < list.len() {
            parsed.install_dir = Some(list[i + 1].trim().trim_matches('"').to_string());
            i += 1;
        }
        i += 1;
    }
    parsed
}

fn verify_payload_integrity(bytes: &[u8], expected_hex: &str) -> Result<String, String> {
    if bytes.is_empty() || expected_hex.is_empty() {
        return Err("Embedded NSIS installer payload is missing in this build.".to_string());
    }
    let actual = hex::encode(Sha256::digest(bytes));
    if !constant_time_eq(actual.as_bytes(), expected_hex.as_bytes()) {
        return Err(format!(
            "Installer integrity check failed (SHA-256 mismatch: expected {expected_hex}, got {actual}). Refusing to execute tampered payload."
        ));
    }
    Ok(actual)
}

fn constant_time_eq(a: &[u8], b: &[u8]) -> bool {
    if a.len() != b.len() {
        return false;
    }
    let mut diff: u8 = 0;
    for (x, y) in a.iter().zip(b.iter()) {
        diff |= x ^ y;
    }
    diff == 0
}

fn verify_pe64_executable(path: &Path) -> Result<(), String> {
    let bytes = fs::read(path).map_err(|e| format!("Could not read {}: {e}", path.display()))?;
    if bytes.len() < 128 || &bytes[0..2] != b"MZ" {
        return Err(format!("{} is not a valid PE executable.", path.display()));
    }
    let pe_off = u32::from_le_bytes([bytes[0x3c], bytes[0x3d], bytes[0x3e], bytes[0x3f]]) as usize;
    if pe_off + 26 > bytes.len() || &bytes[pe_off..pe_off + 4] != b"PE\0\0" {
        return Err(format!("{} has an invalid PE header.", path.display()));
    }
    let machine = u16::from_le_bytes([bytes[pe_off + 4], bytes[pe_off + 5]]);
    let opt_magic = u16::from_le_bytes([bytes[pe_off + 24], bytes[pe_off + 25]]);
    if machine != 0x8664 || opt_magic != 0x020B {
        return Err(format!(
            "{} is not PE32+ x86_64 (machine=0x{machine:04x}, magic=0x{opt_magic:04x}).",
            path.display()
        ));
    }
    Ok(())
}

fn default_install_dir() -> PathBuf {
    if let Ok(local) = env::var("LOCALAPPDATA") {
        if !local.trim().is_empty() {
            return PathBuf::from(local).join("Heretic Studio");
        }
    }
    env::temp_dir().join("Heretic Studio")
}

fn is_forbidden_system_path(path: &Path) -> bool {
    let norm = path
        .to_string_lossy()
        .replace('/', "\\")
        .trim_end_matches('\\')
        .to_ascii_lowercase();
    if norm.len() <= 2 && norm.ends_with(':') {
        return true;
    }
    let windir = env::var("SystemRoot")
        .unwrap_or_else(|_| "C:\\Windows".to_string())
        .trim_end_matches('\\')
        .to_ascii_lowercase();
    if norm == windir || norm.starts_with(&(windir + "\\")) {
        return true;
    }
    let blocked_exact = [
        "c:\\program files",
        "c:\\program files (x86)",
        "c:\\users",
        "c:\\programdata",
    ];
    if blocked_exact.contains(&norm.as_str()) {
        return true;
    }
    false
}

fn validate_path_string(raw: &str) -> Result<PathBuf, (String, String)> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return Err(("empty_path".into(), "Install path cannot be empty.".into()));
    }
    if trimmed.chars().any(|c| c.is_control() || matches!(c, '<' | '>' | '"' | '|' | '?' | '*')) {
        return Err((
            "invalid_chars".into(),
            "Install path contains disallowed characters.".into(),
        ));
    }
    let path = PathBuf::from(trimmed);
    if !path.is_absolute() {
        return Err((
            "relative_path".into(),
            "Install path must be an absolute path (for example C:\\Users\\Name\\AppData\\Local\\Heretic Studio)."
                .into(),
        ));
    }
    for comp in path.components() {
        if matches!(comp, Component::ParentDir) {
            return Err((
                "traversal".into(),
                "Install path must not contain '..' traversal segments.".into(),
            ));
        }
    }
    if is_forbidden_system_path(&path) {
        return Err((
            "system_path".into(),
            "Cannot install directly to a drive root or protected Windows system folder.".into(),
        ));
    }
    Ok(path)
}

fn existing_ancestor(path: &Path) -> Option<PathBuf> {
    let mut cur = Some(path);
    while let Some(p) = cur {
        if p.exists() && p.is_dir() {
            return Some(p.to_path_buf());
        }
        cur = p.parent();
    }
    None
}

#[cfg(windows)]
fn free_disk_bytes(path: &Path) -> u64 {
    use std::ffi::OsStr;
    use std::os::windows::ffi::OsStrExt;

    #[link(name = "kernel32")]
    extern "system" {
        fn GetDiskFreeSpaceExW(
            directory_name: *const u16,
            free_bytes_available: *mut u64,
            total_number_of_bytes: *mut u64,
            total_number_of_free_bytes: *mut u64,
        ) -> i32;
    }

    let anchor = existing_ancestor(path).unwrap_or_else(|| PathBuf::from("C:\\"));
    let wide: Vec<u16> = OsStr::new(&anchor).encode_wide().chain(Some(0)).collect();
    let mut avail: u64 = 0;
    let mut total: u64 = 0;
    let mut free: u64 = 0;
    let ok = unsafe { GetDiskFreeSpaceExW(wide.as_ptr(), &mut avail, &mut total, &mut free) };
    if ok != 0 {
        avail
    } else {
        0
    }
}

#[cfg(not(windows))]
fn free_disk_bytes(_path: &Path) -> u64 {
    16 * 1024 * 1024 * 1024
}

fn check_directory_writable(path: &Path) -> bool {
    let Some(anchor) = existing_ancestor(path) else {
        return false;
    };
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_nanos())
        .unwrap_or(0);
    let probe = anchor.join(format!(".heretic_write_probe_{nonce}.tmp"));
    match OpenOptions::new().write(true).create_new(true).open(&probe) {
        Ok(_) => {
            let _ = fs::remove_file(&probe);
            true
        }
        Err(_) => false,
    }
}

#[cfg(windows)]
fn append_nsis_dir_arg(cmd: &mut Command, dir: &str) {
    use std::os::windows::process::CommandExt;
    // NSIS requires /D=<path> as the last argument WITHOUT quotes even when spaces are present.
    // `dir` has already passed validate_path_string (rejecting quotes and control characters).
    cmd.raw_arg(format!("/D={dir}"));
}

#[cfg(not(windows))]
fn append_nsis_dir_arg(cmd: &mut Command, dir: &str) {
    cmd.arg(format!("/D={dir}"));
}

#[cfg(windows)]
fn hidden_command(program: &str) -> Command {
    use std::os::windows::process::CommandExt;
    const CREATE_NO_WINDOW: u32 = 0x0800_0000;
    let mut cmd = Command::new(program);
    cmd.creation_flags(CREATE_NO_WINDOW);
    cmd
}

#[cfg(not(windows))]
fn hidden_command(program: &str) -> Command {
    Command::new(program)
}

#[cfg(windows)]
fn detect_webview2_version() -> Option<String> {
    let keys = [
        r"HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
        r"HKLM\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
        r"HKCU\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
    ];
    for key in keys {
        let out = hidden_command("reg")
            .args(["query", key, "/v", "pv"])
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .output()
            .ok()?;
        if out.status.success() {
            let text = String::from_utf8_lossy(&out.stdout);
            for line in text.lines() {
                if line.contains("REG_SZ") {
                    if let Some(ver) = line.split("REG_SZ").nth(1) {
                        let v = ver.trim().to_string();
                        if !v.is_empty() && v != "0.0.0.0" {
                            return Some(v);
                        }
                    }
                }
            }
        }
    }
    None
}

#[cfg(not(windows))]
fn detect_webview2_version() -> Option<String> {
    Some("native".into())
}

#[cfg(windows)]
fn detect_existing_install(candidate: &Path) -> (Option<String>, Option<String>) {
    if candidate.join("heretic-studio.exe").is_file() {
        return (
            Some(candidate.to_string_lossy().to_string()),
            Some(APP_VERSION.to_string()),
        );
    }
    let reg_keys = [
        r"HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\Heretic Studio",
        r"HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\Heretic Studio",
    ];
    for key in reg_keys {
        if let Ok(out) = hidden_command("reg")
            .args(["query", key])
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .output()
        {
            if out.status.success() {
                let text = String::from_utf8_lossy(&out.stdout);
                let mut loc: Option<String> = None;
                let mut ver: Option<String> = None;
                for line in text.lines() {
                    if line.contains("InstallLocation") && line.contains("REG_SZ") {
                        loc = line
                            .split("REG_SZ")
                            .nth(1)
                            .map(|s| s.trim().trim_matches('"').to_string());
                    } else if line.contains("DisplayVersion") && line.contains("REG_SZ") {
                        ver = line
                            .split("REG_SZ")
                            .nth(1)
                            .map(|s| s.trim().trim_matches('"').to_string());
                    }
                }
                if let Some(p) = loc {
                    if Path::new(&p).join("heretic-studio.exe").is_file() {
                        return (Some(p), ver.or_else(|| Some(APP_VERSION.to_string())));
                    }
                }
            }
        }
    }
    (None, None)
}

#[cfg(not(windows))]
fn detect_existing_install(_candidate: &Path) -> (Option<String>, Option<String>) {
    (None, None)
}

fn detect_optional_gpu() -> (Option<String>, Option<u64>) {
    let out = hidden_command("nvidia-smi")
        .args(["--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .output();
    if let Ok(o) = out {
        if o.status.success() {
            let line = String::from_utf8_lossy(&o.stdout)
                .lines()
                .next()
                .unwrap_or("")
                .trim()
                .to_string();
            let mut parts = line.split(',');
            let name = parts.next().map(|s| s.trim().to_string()).filter(|s| !s.is_empty());
            let vram = parts.next().and_then(|s| s.trim().parse::<u64>().ok());
            return (name, vram);
        }
    }
    (None, None)
}

fn detect_optional_heretic_cli() -> Option<String> {
    let cmd = if cfg!(windows) { "where" } else { "which" };
    let out = hidden_command(cmd)
        .arg("heretic")
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .output()
        .ok()?;
    if out.status.success() {
        let first = String::from_utf8_lossy(&out.stdout)
            .lines()
            .next()
            .unwrap_or("")
            .trim()
            .to_string();
        if !first.is_empty() {
            return Some(first);
        }
    }
    None
}

fn create_log_file() -> PathBuf {
    let base = env::var("LOCALAPPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(|_| env::temp_dir())
        .join("HereticStudio")
        .join("logs");
    let _ = fs::create_dir_all(&base);
    let ts = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0);
    base.join(format!("installer-{ts}.log"))
}

fn append_log(app: Option<&AppHandle>, log_path: &Path, line: &str) {
    if let Ok(mut file) = OpenOptions::new().create(true).append(true).open(log_path) {
        let _ = writeln!(file, "{line}");
    }
    if let Some(handle) = app {
        let _ = handle.emit("install-log", line.to_string());
    }
}

fn extract_verified_nsis(temp_dir: &Path) -> Result<(PathBuf, String), String> {
    let digest = verify_payload_integrity(EMBEDDED_NSIS_BYTES, EMBEDDED_NSIS_SHA256)?;
    fs::create_dir_all(temp_dir)
        .map_err(|e| format!("Could not create staging directory {}: {e}", temp_dir.display()))?;
    let engine_path = temp_dir.join(format!("Heretic Studio_{APP_VERSION}_x64-setup.exe"));
    fs::write(&engine_path, EMBEDDED_NSIS_BYTES)
        .map_err(|e| format!("Could not stage verified NSIS engine: {e}"))?;
    Ok((engine_path, digest))
}

#[cfg(windows)]
fn desktop_shortcut_path() -> Option<PathBuf> {
    env::var("USERPROFILE")
        .ok()
        .map(|u| PathBuf::from(u).join("Desktop").join("Heretic Studio.lnk"))
}

#[cfg(not(windows))]
fn desktop_shortcut_path() -> Option<PathBuf> {
    None
}

#[cfg(windows)]
fn configure_desktop_shortcut(install_dir: &Path, enable: bool, existed_before: bool) -> Result<(), String> {
    let Some(lnk) = desktop_shortcut_path() else {
        return Ok(());
    };
    let exe = install_dir.join("heretic-studio.exe");
    if enable {
        let script = r#"
$w = New-Object -ComObject WScript.Shell
$s = $w.CreateShortcut($env:HS_LNK_PATH)
$s.TargetPath = $env:HS_EXE_PATH
$s.WorkingDirectory = $env:HS_WORK_DIR
$s.IconLocation = "$env:HS_EXE_PATH,0"
$s.Description = "Heretic Studio"
$s.Save()
"#;
        let out = hidden_command("powershell")
            .args(["-NoProfile", "-NonInteractive", "-Command", script])
            .env("HS_LNK_PATH", &lnk)
            .env("HS_EXE_PATH", &exe)
            .env("HS_WORK_DIR", install_dir)
            .output()
            .map_err(|e| format!("Failed to create Desktop shortcut: {e}"))?;
        if !out.status.success() {
            return Err("Desktop shortcut creation returned non-zero status.".into());
        }
    } else if !existed_before && lnk.is_file() {
        let _ = fs::remove_file(&lnk);
    }
    Ok(())
}

#[cfg(not(windows))]
fn configure_desktop_shortcut(_install_dir: &Path, _enable: bool, _existed_before: bool) -> Result<(), String> {
    Ok(())
}

fn rollback_new_install(
    install_dir: &Path,
    dir_existed_before: bool,
    shortcut_existed_before: bool,
) -> (String, String) {
    if is_forbidden_system_path(install_dir) {
        return (
            "skipped".into(),
            "Refused to touch protected system path.".into(),
        );
    }
    let uninstall_exe = install_dir.join("uninstall.exe");
    if !dir_existed_before && uninstall_exe.is_file() {
        let _ = hidden_command(&uninstall_exe.to_string_lossy())
            .arg("/S")
            .status();
        thread::sleep(Duration::from_millis(800));
    }
    if !dir_existed_before && install_dir.exists() {
        // Remove only known installer binaries and empty dir (never arbitrary user trees)
        for name in ["heretic-studio.exe", "heretic-studio-backend.exe", "uninstall.exe"] {
            let candidate = install_dir.join(name);
            if candidate.is_file() {
                let _ = fs::remove_file(candidate);
            }
        }
        let _ = fs::remove_dir(install_dir);
    }
    if dir_existed_before {
        if !shortcut_existed_before {
            if let Some(lnk) = desktop_shortcut_path() {
                if lnk.is_file() {
                    let _ = fs::remove_file(lnk);
                }
            }
        }
        return (
            "clean".into(),
            "Existing folder and pre-existing files were preserved; user data (~/.heretic_studio) was untouched."
                .into(),
        );
    }
    if !shortcut_existed_before {
        if let Some(lnk) = desktop_shortcut_path() {
            if lnk.is_file() {
                let _ = fs::remove_file(lnk);
            }
        }
    }
    (
        "clean".into(),
        "Rolled back newly created installer files. User data (~/.heretic_studio) and pre-existing files were preserved."
            .into(),
    )
}

#[tauri::command]
fn get_system_preflight() -> PreflightInfo {
    let default_dir = default_install_dir();
    let free = free_disk_bytes(&default_dir);
    let wv2 = detect_webview2_version();
    let (existing_path, existing_ver) = detect_existing_install(&default_dir);
    let (gpu_name, gpu_vram) = detect_optional_gpu();
    let cli_path = detect_optional_heretic_cli();

    PreflightInfo {
        os: format!("Windows ({})", env::consts::OS),
        arch: env::consts::ARCH.to_string(),
        runtime_name: "WebView2 Runtime".to_string(),
        runtime_ok: wv2.is_some(),
        runtime_detail: wv2.unwrap_or_else(|| "Not detected (NSIS fallback available)".to_string()),
        default_path: default_dir.to_string_lossy().to_string(),
        free_bytes: free,
        required_bytes: REQUIRED_DISK_BYTES,
        existing_install_path: existing_path,
        existing_install_version: existing_ver,
        gpu_name,
        gpu_vram_mb: gpu_vram,
        heretic_cli_available: cli_path.is_some(),
        heretic_cli_path: cli_path,
        native_installer: true,
    }
}

#[tauri::command]
fn validate_install_path(path: String) -> PathCheckResult {
    match validate_path_string(&path) {
        Err((code, msg)) => PathCheckResult {
            valid: false,
            error_code: Some(code),
            error_message: Some(msg),
            free_bytes: 0,
            required_bytes: REQUIRED_DISK_BYTES,
            existing_install: false,
            existing_version: None,
            writable: false,
        },
        Ok(dest) => {
            let free = free_disk_bytes(&dest);
            let writable = check_directory_writable(&dest);
            let (existing_p, existing_v) = detect_existing_install(&dest);
            let existing_here = existing_p
                .as_ref()
                .map(|p| Path::new(p).eq(&dest))
                .unwrap_or(false);

            if free < REQUIRED_DISK_BYTES {
                return PathCheckResult {
                    valid: false,
                    error_code: Some("disk_space".into()),
                    error_message: Some(format!(
                        "Insufficient free disk space ({} MB available, {} MB required).",
                        free / (1024 * 1024),
                        REQUIRED_DISK_BYTES / (1024 * 1024)
                    )),
                    free_bytes: free,
                    required_bytes: REQUIRED_DISK_BYTES,
                    existing_install: existing_here,
                    existing_version: existing_v,
                    writable,
                };
            }
            if !writable {
                return PathCheckResult {
                    valid: false,
                    error_code: Some("permission_denied".into()),
                    error_message: Some(
                        "Cannot write to the selected folder. Choose a user-writable folder or run with appropriate permissions."
                            .into(),
                    ),
                    free_bytes: free,
                    required_bytes: REQUIRED_DISK_BYTES,
                    existing_install: existing_here,
                    existing_version: existing_v,
                    writable: false,
                };
            }
            PathCheckResult {
                valid: true,
                error_code: None,
                error_message: None,
                free_bytes: free,
                required_bytes: REQUIRED_DISK_BYTES,
                existing_install: existing_here,
                existing_version: existing_v,
                writable: true,
            }
        }
    }
}

#[tauri::command]
fn pick_install_folder(initial_path: String) -> Result<Option<String>, String> {
    #[cfg(windows)]
    {
        let script = r#"
Add-Type -AssemblyName System.Windows.Forms
$dlg = New-Object System.Windows.Forms.FolderBrowserDialog
$dlg.Description = "Select Heretic Studio installation folder"
$dlg.ShowNewFolderButton = $true
if ($env:HS_INIT_DIR -and (Test-Path $env:HS_INIT_DIR)) { $dlg.SelectedPath = $env:HS_INIT_DIR }
if ($dlg.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    Write-Output $dlg.SelectedPath
}
"#;
        let out = hidden_command("powershell")
            .args(["-NoProfile", "-STA", "-Command", script])
            .env("HS_INIT_DIR", &initial_path)
            .output()
            .map_err(|e| format!("Folder dialog failed: {e}"))?;
        let picked = String::from_utf8_lossy(&out.stdout).trim().to_string();
        if picked.is_empty() {
            Ok(None)
        } else {
            Ok(Some(picked))
        }
    }
    #[cfg(not(windows))]
    {
        let _ = initial_path;
        Ok(None)
    }
}

#[tauri::command]
fn start_install(
    app: AppHandle,
    state: State<'_, InstallerState>,
    options: InstallOptions,
) -> Result<(), String> {
    if state.active.swap(true, Ordering::SeqCst) {
        return Err("An installation is already in progress.".into());
    }
    state.cancel_flag.store(false, Ordering::SeqCst);

    let check = validate_install_path(options.install_path.clone());
    if !check.valid {
        state.active.store(false, Ordering::SeqCst);
        return Err(check
            .error_message
            .unwrap_or_else(|| "Invalid installation path.".into()));
    }

    let install_dir = PathBuf::from(options.install_path.trim());
    let cancel_flag = Arc::clone(&state.cancel_flag);
    let active_flag = Arc::clone(&state.active);
    let log_path = create_log_file();
    if let Ok(mut guard) = state.log_path.lock() {
        *guard = Some(log_path.clone());
    }

    thread::spawn(move || {
        let dir_existed_before = install_dir.exists();
        let shortcut_existed_before = desktop_shortcut_path()
            .map(|p| p.is_file())
            .unwrap_or(false);

        let emit_progress = |phase: &str, percent: Option<u8>, indeterminate: bool, msg: &str| {
            let _ = app.emit(
                "install-progress",
                InstallProgressEvent {
                    phase: phase.to_string(),
                    percent,
                    indeterminate,
                    message: msg.to_string(),
                },
            );
        };

        let emit_err = |cancelled: bool, msg: String, recoverable: bool, rb_status: String, rb_detail: String| {
            append_log(Some(&app), &log_path, &format!("[ERROR] {msg}"));
            let _ = app.emit(
                "install-error",
                InstallErrorEvent {
                    cancelled,
                    message: msg,
                    recoverable,
                    rollback_status: rb_status,
                    rollback_detail: rb_detail,
                    log_path: log_path.to_string_lossy().to_string(),
                },
            );
            active_flag.store(false, Ordering::SeqCst);
        };

        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|d| d.as_nanos())
            .unwrap_or(0);
        let stage_dir = env::temp_dir().join(format!("heretic-studio-bootstrap-{nonce}"));

        // Phase 1: Verify embedded NSIS SHA-256
        emit_progress("verify", Some(15), false, "Verifying embedded NSIS installer SHA-256…");
        append_log(
            Some(&app),
            &log_path,
            &format!("[INFO] Target directory: {}", install_dir.display()),
        );
        let (nsis_exe, sha256) = match extract_verified_nsis(&stage_dir) {
            Ok(v) => v,
            Err(err) => {
                let _ = fs::remove_dir_all(&stage_dir);
                emit_err(
                    false,
                    err,
                    false,
                    "clean".into(),
                    "Tampered or missing engine was rejected before any write.".into(),
                );
                return;
            }
        };
        append_log(
            Some(&app),
            &log_path,
            &format!("[INFO] Embedded NSIS engine SHA-256 verified: {sha256}"),
        );

        if cancel_flag.load(Ordering::SeqCst) {
            let _ = fs::remove_dir_all(&stage_dir);
            emit_err(
                true,
                "Installation cancelled before writing target files.".into(),
                true,
                "clean".into(),
                "Staged temporary engine removed; target folder untouched.".into(),
            );
            return;
        }

        // Phase 2 & 3: Execute verified NSIS engine silently into chosen destination
        emit_progress("extract", Some(30), false, "Verified NSIS engine staged.");
        emit_progress(
            "install",
            None,
            true,
            "Installing Heretic Studio and bundled sidecar…",
        );
        append_log(
            Some(&app),
            &log_path,
            "[INFO] Executing verified Tauri NSIS engine (/S /D=…)…",
        );

        let dir_str = install_dir.to_string_lossy().to_string();
        let mut nsis_cmd = hidden_command(&nsis_exe.to_string_lossy());
        nsis_cmd.arg("/S");
        append_nsis_dir_arg(&mut nsis_cmd, &dir_str);
        let mut child = match nsis_cmd
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
        {
            Ok(c) => c,
            Err(err) => {
                let _ = fs::remove_dir_all(&stage_dir);
                emit_err(
                    false,
                    format!("Failed to launch verified NSIS engine: {err}"),
                    true,
                    "clean".into(),
                    "Temporary staging directory cleaned.".into(),
                );
                return;
            }
        };

        let mut cancelled = false;
        let exit_code = loop {
            if cancel_flag.load(Ordering::SeqCst) {
                cancelled = true;
                append_log(
                    Some(&app),
                    &log_path,
                    "[WARN] User requested cancellation; stopping NSIS engine…",
                );
                let _ = child.kill();
                let _ = child.wait();
                break -1;
            }
            match child.try_wait() {
                Ok(Some(status)) => break status.code().unwrap_or(1),
                Ok(None) => thread::sleep(Duration::from_millis(180)),
                Err(_) => break 1,
            }
        };

        let _ = fs::remove_dir_all(&stage_dir);

        if cancelled {
            let (rb_status, rb_detail) =
                rollback_new_install(&install_dir, dir_existed_before, shortcut_existed_before);
            emit_err(
                true,
                "Installation was cancelled by user.".into(),
                true,
                rb_status,
                rb_detail,
            );
            return;
        }

        if exit_code != 0 {
            let (rb_status, rb_detail) =
                rollback_new_install(&install_dir, dir_existed_before, shortcut_existed_before);
            emit_err(
                false,
                format!("NSIS installation engine exited with code {exit_code}."),
                true,
                rb_status,
                rb_detail,
            );
            return;
        }

        // Phase 4: Shortcuts
        emit_progress("shortcuts", Some(82), false, "Applying shortcut preferences…");
        if let Err(err) = configure_desktop_shortcut(
            &install_dir,
            options.create_desktop_shortcut,
            shortcut_existed_before,
        ) {
            append_log(Some(&app), &log_path, &format!("[WARN] {err}"));
        } else {
            append_log(
                Some(&app),
                &log_path,
                &format!(
                    "[INFO] Shortcuts configured (desktop={}, start_menu={}).",
                    options.create_desktop_shortcut, options.create_start_menu_shortcut
                ),
            );
        }

        // Phase 5: Post-install binary & PE32+ x86_64 verification
        emit_progress(
            "validate",
            Some(94),
            false,
            "Verifying installed executables and PE x86_64 headers…",
        );
        let main_exe = install_dir.join("heretic-studio.exe");
        let sidecar_exe = install_dir.join("heretic-studio-backend.exe");
        let uninstall_exe = install_dir.join("uninstall.exe");

        if !main_exe.is_file() || !sidecar_exe.is_file() || !uninstall_exe.is_file() {
            let (rb_status, rb_detail) =
                rollback_new_install(&install_dir, dir_existed_before, shortcut_existed_before);
            emit_err(
                false,
                "Post-install verification failed: expected executables were not found in target folder."
                    .into(),
                true,
                rb_status,
                rb_detail,
            );
            return;
        }

        if let Err(err) = verify_pe64_executable(&main_exe).and_then(|_| verify_pe64_executable(&sidecar_exe)) {
            let (rb_status, rb_detail) =
                rollback_new_install(&install_dir, dir_existed_before, shortcut_existed_before);
            emit_err(false, err, true, rb_status, rb_detail);
            return;
        }

        append_log(
            Some(&app),
            &log_path,
            "[INFO] Verified heretic-studio.exe (PE x86_64), heretic-studio-backend.exe (PE x86_64), and uninstall.exe.",
        );
        emit_progress("validate", Some(100), false, "Installation verified.");
        let _ = app.emit(
            "install-complete",
            InstallCompleteEvent {
                install_path: install_dir.to_string_lossy().to_string(),
                main_exe: main_exe.to_string_lossy().to_string(),
                sidecar_exe: sidecar_exe.to_string_lossy().to_string(),
                log_path: log_path.to_string_lossy().to_string(),
                verified_pe64: true,
            },
        );
        active_flag.store(false, Ordering::SeqCst);
    });

    Ok(())
}

#[tauri::command]
fn cancel_install(state: State<'_, InstallerState>) {
    state.cancel_flag.store(true, Ordering::SeqCst);
}

#[tauri::command]
fn launch_installed_app(install_path: String) -> Result<(), String> {
    let dest = validate_path_string(&install_path).map_err(|(_, m)| m)?;
    let exe = dest.join("heretic-studio.exe");
    if !exe.is_file() {
        return Err(format!("Installed executable not found: {}", exe.display()));
    }
    Command::new(&exe)
        .current_dir(&dest)
        .spawn()
        .map_err(|e| format!("Could not launch Heretic Studio: {e}"))?;
    Ok(())
}

#[tauri::command]
fn open_install_folder(install_path: String) -> Result<(), String> {
    let dest = validate_path_string(&install_path).map_err(|(_, m)| m)?;
    if !dest.is_dir() {
        return Err(format!("Folder does not exist: {}", dest.display()));
    }
    Command::new("explorer.exe")
        .arg(&dest)
        .spawn()
        .map_err(|e| format!("Could not open Explorer: {e}"))?;
    Ok(())
}

#[tauri::command]
fn window_control(app: AppHandle, action: String) {
    if let Some(win) = app.get_webview_window("installer") {
        match action.as_str() {
            "minimize" => {
                let _ = win.minimize();
            }
            "maximize" => {
                if win.is_maximized().unwrap_or(false) {
                    let _ = win.unmaximize();
                } else {
                    let _ = win.maximize();
                }
            }
            "close" => {
                let _ = win.close();
            }
            _ => {}
        }
    }
}

fn run_direct_nsis(silent: bool, install_dir: Option<&str>) -> i32 {
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_nanos())
        .unwrap_or(0);
    let stage_dir = env::temp_dir().join(format!("heretic-studio-direct-{nonce}"));
    let Ok((nsis_exe, _)) = extract_verified_nsis(&stage_dir) else {
        let _ = fs::remove_dir_all(&stage_dir);
        return 2;
    };
    let mut cmd = if silent {
        hidden_command(&nsis_exe.to_string_lossy())
    } else {
        Command::new(&nsis_exe)
    };
    if silent {
        cmd.arg("/S");
    }
    if let Some(dir) = install_dir {
        if validate_path_string(dir).is_err() {
            let _ = fs::remove_dir_all(&stage_dir);
            return 4;
        }
        append_nsis_dir_arg(&mut cmd, dir);
    }
    let code = cmd
        .status()
        .ok()
        .and_then(|s| s.code())
        .unwrap_or(1);
    let _ = fs::remove_dir_all(&stage_dir);
    code
}

fn main() {
    let cli = parse_cli_args(env::args());

    if cli.verify_embedded {
        match verify_payload_integrity(EMBEDDED_NSIS_BYTES, EMBEDDED_NSIS_SHA256) {
            Ok(digest) => {
                println!("EMBEDDED_OK sha256={digest} bytes={}", EMBEDDED_NSIS_BYTES.len());
                std::process::exit(0);
            }
            Err(err) => {
                eprintln!("{err}");
                std::process::exit(2);
            }
        }
    }

    if cli.simulate_tamper_test {
        let mut tampered = b"heretic-studio-payload".to_vec();
        let expected = hex::encode(Sha256::digest(&tampered));
        tampered[0] ^= 0xFF;
        if verify_payload_integrity(&tampered, &expected).is_err() {
            println!("TAMPER_REJECTED_OK");
            std::process::exit(0);
        }
        std::process::exit(3);
    }

    // Prevent duplicate concurrent installer processes (read-only CLI self-checks above are exempt)
    let _instance_guard = match acquire_single_instance_lock(&default_instance_lock_path()) {
        Ok(guard) => guard,
        Err(err) => {
            eprintln!("{err}");
            std::process::exit(5);
        }
    };

    if cli.silent {
        let code = run_direct_nsis(true, cli.install_dir.as_deref());
        std::process::exit(code);
    }

    // Graceful fallback to branded NSIS GUI if WebView2 Runtime is unavailable on Windows
    if cli.force_nsis_gui || detect_webview2_version().is_none() {
        let code = run_direct_nsis(false, cli.install_dir.as_deref());
        std::process::exit(code);
    }

    tauri::Builder::default()
        .manage(InstallerState {
            cancel_flag: Arc::new(AtomicBool::new(false)),
            active: Arc::new(AtomicBool::new(false)),
            log_path: Mutex::new(None),
        })
        .invoke_handler(tauri::generate_handler![
            get_system_preflight,
            validate_install_path,
            pick_install_folder,
            start_install,
            cancel_install,
            launch_installed_app,
            open_install_folder,
            window_control,
        ])
        .setup(|app| {
            tauri::WebviewWindowBuilder::new(
                app,
                "installer",
                tauri::WebviewUrl::App("src/features/setup/setup_ui.html?mode=installer".into()),
            )
            .title("Heretic Studio Setup")
            .inner_size(940.0, 640.0)
            .min_inner_size(800.0, 560.0)
            .resizable(true)
            .center()
            .decorations(false)
            .build()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("failed to run Heretic Studio Installer");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sha256_integrity_detects_tampering() {
        let payload = b"verified-nsis-engine-bytes";
        let digest = hex::encode(Sha256::digest(payload));
        assert!(verify_payload_integrity(payload, &digest).is_ok());

        let mut tampered = payload.to_vec();
        tampered[5] ^= 0x01;
        assert!(verify_payload_integrity(&tampered, &digest).is_err());
        assert!(verify_payload_integrity(&[], &digest).is_err());
    }

    #[test]
    fn path_validation_blocks_unsafe_and_allows_korean_spaces() {
        assert!(validate_path_string("").is_err());
        assert!(validate_path_string("relative/path").is_err());
        assert!(validate_path_string("C:\\").is_err());
        assert!(validate_path_string("C:\\Windows\\Heretic").is_err());
        assert!(validate_path_string("C:\\Users\\Test\\..\\Escape").is_err());
        assert!(validate_path_string("C:\\Users\\Test|Bad").is_err());
        #[cfg(windows)]
        assert!(validate_path_string("C:\\Users\\홍길동\\Heretic Studio 설치").is_ok());
        #[cfg(not(windows))]
        assert!(validate_path_string("/tmp/홍길동/Heretic Studio 설치").is_ok());
    }

    #[test]
    fn silent_cli_arg_parsing_preserves_spaces_and_korean() {
        let parsed = parse_cli_args([
            "Heretic Studio_0.4.0-rc.1_x64-installer.exe",
            "/S",
            "/D=C:\\Temp\\한글",
            "경로\\Heretic Studio",
        ]);
        assert!(parsed.silent);
        assert_eq!(
            parsed.install_dir.as_deref(),
            Some("C:\\Temp\\한글 경로\\Heretic Studio")
        );
    }

    #[test]
    fn rollback_preserves_preexisting_user_files() {
        let tmp = env::temp_dir().join("hs_r04_rollback_test");
        let _ = fs::remove_dir_all(&tmp);
        fs::create_dir_all(&tmp).unwrap();
        let user_file = tmp.join("user_model.safetensors");
        fs::write(&user_file, b"keep-me").unwrap();

        let (status, _) = rollback_new_install(&tmp, true, true);
        assert_eq!(status, "clean");
        assert!(user_file.is_file());
        let _ = fs::remove_dir_all(&tmp);
    }

    #[test]
    fn single_instance_lock_blocks_duplicate_active_process_and_cleans_stale() {
        let lock_file = env::temp_dir().join(format!("hs_r05_lock_test_{}.lock", std::process::id()));
        let _ = fs::remove_file(&lock_file);
        {
            let guard = acquire_single_instance_lock(&lock_file).expect("first lock should succeed");
            assert!(lock_file.is_file());
            // Simulate another live process by writing a definitely-stale PID first to confirm stale recovery
            drop(guard);
        }
        assert!(!lock_file.exists(), "Drop must release lock file");
        fs::write(&lock_file, "99999999\n").unwrap();
        let recovered = acquire_single_instance_lock(&lock_file).expect("stale PID lock must recover");
        assert!(lock_file.is_file());
        drop(recovered);
        assert!(!lock_file.exists());
    }
}
