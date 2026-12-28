//! Starts and stops the Python backend. No other Rust file may spawn it.
//! The session token is passed only as an environment variable (never argv).
//!
//! - Production builds (`not(debug_assertions)`) run ONLY the bundled sidecar
//!   binary and fail clearly if it is missing (never falling back to system
//!   Python or traversing parent directories for a repo checkout).
//! - Debug builds (`debug_assertions`) allow launching `backend.tauri_sidecar`
//!   via the project's `.venv` or system Python for local development.

use std::io::{Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
#[cfg(debug_assertions)]
use std::path::Path;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::thread;
use std::time::{Duration, Instant};

const HOST: &str = "127.0.0.1";
const SIDECAR_BASE_NAME: &str = "heretic-studio-backend";
const HEALTH_TIMEOUT: Duration = Duration::from_secs(30);
const GRACE_TIMEOUT: Duration = Duration::from_secs(3);

pub struct Session {
    pub base_url: String,
    pub token: String,
    pub process: BackendProcess,
}

pub struct BackendProcess {
    child: Option<Child>,
    #[cfg(windows)]
    job: isize,
}

impl Drop for BackendProcess {
    fn drop(&mut self) {
        stop(self);
    }
}

pub fn launch() -> Result<Session, String> {
    let port = free_port()?;
    let token = session_token()?;
    let mut command = build_launch_command()?;
    command
        .env("HERETIC_STUDIO_PORT", port.to_string())
        .env("HERETIC_STUDIO_TOKEN", &token)
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(Stdio::inherit());
    reject_token_in_argv(&command, &token)?;
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        const CREATE_NEW_PROCESS_GROUP: u32 = 0x0000_0200;
        command.creation_flags(CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP);
    }
    #[cfg(unix)]
    {
        use std::os::unix::process::CommandExt;
        command.process_group(0);
    }

    let mut child = command
        .spawn()
        .map_err(|err| format!("Could not start backend sidecar: {err}"))?;
    #[cfg(windows)]
    let job = match assign_job(&child) {
        Ok(handle) => handle,
        Err(err) => {
            let pid = child.id();
            let _ = child.kill();
            let _ = child.wait();
            terminate_tree(pid);
            return Err(format!(
                "Refusing to run uncontained backend sidecar because Windows Job Object setup failed: {err}"
            ));
        }
    };
    let mut process = BackendProcess {
        child: Some(child),
        #[cfg(windows)]
        job,
    };
    let base_url = format!("http://{HOST}:{port}");
    let ready = match process.child.as_mut() {
        Some(proc) => wait_until_ready(proc, port, &token),
        None => Err("Backend sidecar process handle was missing after spawn.".to_string()),
    };
    if let Err(err) = ready {
        stop(&mut process);
        return Err(err);
    }
    Ok(Session {
        base_url,
        token,
        process,
    })
}

#[cfg(not(debug_assertions))]
fn build_launch_command() -> Result<Command, String> {
    let binary = resolve_bundled_sidecar()?;
    Ok(Command::new(binary))
}

#[cfg(debug_assertions)]
fn build_launch_command() -> Result<Command, String> {
    if let Ok(binary) = resolve_bundled_sidecar() {
        return Ok(Command::new(binary));
    }
    let root = dev_project_root()?;
    let python = find_dev_python(&root)?;
    let mut command = Command::new(&python.program);
    command
        .args(&python.prefix)
        .arg("-m")
        .arg("backend.tauri_sidecar")
        .current_dir(&root);
    Ok(command)
}

fn resolve_bundled_sidecar() -> Result<PathBuf, String> {
    let exe = std::env::current_exe()
        .map_err(|err| format!("Could not locate current executable: {err}"))?;
    let exe_dir = exe
        .parent()
        .ok_or_else(|| "Current executable has no parent directory.".to_string())?;
    let ext = if cfg!(windows) { ".exe" } else { "" };
    let direct = exe_dir.join(format!("{SIDECAR_BASE_NAME}{ext}"));
    if direct.is_file() {
        return Ok(direct);
    }
    let mut candidates = Vec::new();
    if let Some(triple) = compile_target_triple() {
        candidates.push(exe_dir.join(format!("{SIDECAR_BASE_NAME}-{triple}{ext}")));
        candidates.push(
            exe_dir
                .join("binaries")
                .join(format!("{SIDECAR_BASE_NAME}-{triple}{ext}")),
        );
    }
    candidates.push(exe_dir.join("binaries").join(format!("{SIDECAR_BASE_NAME}{ext}")));
    for candidate in candidates {
        if candidate.is_file() {
            return Ok(candidate);
        }
    }
    Err(format!(
        "Bundled backend sidecar '{SIDECAR_BASE_NAME}{ext}' was not found next to the application executable."
    ))
}

fn compile_target_triple() -> Option<&'static str> {
    if cfg!(all(target_os = "windows", target_arch = "x86_64")) {
        Some("x86_64-pc-windows-msvc")
    } else if cfg!(all(target_os = "windows", target_arch = "aarch64")) {
        Some("aarch64-pc-windows-msvc")
    } else if cfg!(all(target_os = "macos", target_arch = "aarch64")) {
        Some("aarch64-apple-darwin")
    } else if cfg!(all(target_os = "macos", target_arch = "x86_64")) {
        Some("x86_64-apple-darwin")
    } else if cfg!(all(target_os = "linux", target_arch = "x86_64")) {
        Some("x86_64-unknown-linux-gnu")
    } else if cfg!(all(target_os = "linux", target_arch = "aarch64")) {
        Some("aarch64-unknown-linux-gnu")
    } else {
        None
    }
}

fn reject_token_in_argv(command: &Command, token: &str) -> Result<(), String> {
    if token.is_empty() {
        return Err("Session token was empty.".into());
    }
    let program = command.get_program().to_string_lossy();
    if program.contains(token) {
        return Err("Refusing to pass the session token on the command line.".into());
    }
    for arg in command.get_args() {
        if arg.to_string_lossy().contains(token) {
            return Err("Refusing to pass the session token on the command line.".into());
        }
    }
    Ok(())
}

fn session_token() -> Result<String, String> {
    let mut bytes = [0u8; 32];
    getrandom::getrandom(&mut bytes)
        .map_err(|err| format!("Could not generate a session token: {err}"))?;
    Ok(base64url(&bytes))
}

fn base64url(data: &[u8]) -> String {
    const TABLE: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    let mut out = String::new();
    let mut index = 0;
    while index + 3 <= data.len() {
        let value = ((data[index] as u32) << 16)
            | ((data[index + 1] as u32) << 8)
            | data[index + 2] as u32;
        out.push(TABLE[((value >> 18) & 63) as usize] as char);
        out.push(TABLE[((value >> 12) & 63) as usize] as char);
        out.push(TABLE[((value >> 6) & 63) as usize] as char);
        out.push(TABLE[(value & 63) as usize] as char);
        index += 3;
    }
    if index < data.len() {
        let rest = data.len() - index;
        let mut value = (data[index] as u32) << 16;
        if rest == 2 {
            value |= (data[index + 1] as u32) << 8;
        }
        out.push(TABLE[((value >> 18) & 63) as usize] as char);
        out.push(TABLE[((value >> 12) & 63) as usize] as char);
        if rest == 2 {
            out.push(TABLE[((value >> 6) & 63) as usize] as char);
        }
    }
    out
}

fn free_port() -> Result<u16, String> {
    let listener =
        TcpListener::bind((HOST, 0)).map_err(|err| format!("Could not bind {HOST}: {err}"))?;
    let port = listener
        .local_addr()
        .map_err(|err| format!("Could not read the free port: {err}"))?
        .port();
    drop(listener);
    Ok(port)
}

/// Verify both `/api/health` and an authenticated endpoint (`/api/secrets`)
/// using the session token generated for this launch so we never accept a
/// stale or unrelated process listening on the same loopback port.
fn wait_until_ready(child: &mut Child, port: u16, token: &str) -> Result<(), String> {
    let deadline = Instant::now() + HEALTH_TIMEOUT;
    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    let mut last_status = String::from("no response");
    while Instant::now() < deadline {
        match child.try_wait() {
            Ok(Some(status)) => {
                return Err(format!(
                    "Backend sidecar exited before becoming ready ({status})."
                ));
            }
            Ok(None) => {}
            Err(err) => {
                last_status = format!("process check error: {err}");
            }
        }
        if let Some(health_status) = http_get_status(&addr, port, "/api/health", None) {
            if health_status == 200 {
                match http_get_status(&addr, port, "/api/secrets", Some(token)) {
                    Some(200) => {
                        if let Some(401) = http_get_status(&addr, port, "/api/secrets", None) {
                            return Ok(());
                        }
                        last_status = String::from("auth check did not reject unauthenticated request");
                    }
                    Some(status) => {
                        last_status = format!("authenticated check HTTP {status}");
                    }
                    None => {
                        last_status = String::from("authenticated check no response");
                    }
                }
            } else {
                last_status = format!("health HTTP {health_status}");
            }
        }
        thread::sleep(Duration::from_millis(150));
    }
    Err(format!(
        "Backend readiness verification failed after {} seconds ({last_status}).",
        HEALTH_TIMEOUT.as_secs()
    ))
}

fn http_get_status(addr: &SocketAddr, port: u16, path: &str, bearer_token: Option<&str>) -> Option<u16> {
    let mut stream = TcpStream::connect_timeout(addr, Duration::from_millis(250)).ok()?;
    let _ = stream.set_read_timeout(Some(Duration::from_millis(800)));
    let _ = stream.set_write_timeout(Some(Duration::from_millis(800)));
    let auth_header = match bearer_token {
        Some(token) => format!("Authorization: Bearer {token}\r\n"),
        None => String::new(),
    };
    let request = format!(
        "GET {path} HTTP/1.1\r\nHost: {HOST}:{port}\r\n{auth_header}Connection: close\r\n\r\n"
    );
    stream.write_all(request.as_bytes()).ok()?;
    let mut body = Vec::new();
    let _ = stream.read_to_end(&mut body);
    let text = String::from_utf8_lossy(&body);
    http_status(&text)
}

fn http_status(raw: &str) -> Option<u16> {
    let line = raw.lines().next()?;
    let mut parts = line.split_whitespace();
    let version = parts.next()?;
    if !version.starts_with("HTTP/") {
        return None;
    }
    parts.next()?.parse().ok()
}

#[cfg(debug_assertions)]
struct PythonCommand {
    program: PathBuf,
    prefix: Vec<String>,
}

#[cfg(debug_assertions)]
fn find_dev_python(root: &Path) -> Result<PythonCommand, String> {
    let venv = if cfg!(windows) {
        root.join(".venv").join("Scripts").join("python.exe")
    } else {
        root.join(".venv").join("bin").join("python")
    };
    if venv.is_file() {
        return Ok(PythonCommand {
            program: venv,
            prefix: Vec::new(),
        });
    }
    let candidates: &[(&str, &[&str])] = if cfg!(windows) {
        &[("python", &[]), ("py", &["-3"])]
    } else {
        &[("python3", &[]), ("python", &[])]
    };
    for (program, prefix) in candidates {
        if command_runs(program, prefix) {
            return Ok(PythonCommand {
                program: PathBuf::from(program),
                prefix: prefix.iter().map(|part| (*part).to_string()).collect(),
            });
        }
    }
    Err("Python was not found for dev mode.".into())
}

#[cfg(debug_assertions)]
fn command_runs(program: &str, prefix: &[&str]) -> bool {
    let mut command = Command::new(program);
    command
        .args(prefix)
        .arg("--version")
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000);
    }
    command.status().map(|status| status.success()).unwrap_or(false)
}

#[cfg(debug_assertions)]
fn dev_project_root() -> Result<PathBuf, String> {
    let mut starts = Vec::new();
    if let Ok(cwd) = std::env::current_dir() {
        starts.push(cwd);
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            starts.push(dir.to_path_buf());
        }
    }
    for start in starts {
        let mut dir = start;
        for _ in 0..8 {
            if dir.join("backend").join("tauri_sidecar.py").is_file() {
                return Ok(dir);
            }
            if !dir.pop() {
                break;
            }
        }
    }
    Err("Could not find the Heretic Studio project root for dev mode.".into())
}

fn stop(process: &mut BackendProcess) {
    let Some(mut child) = process.child.take() else {
        close_job(process);
        return;
    };
    drop(child.stdin.take());
    let pid = child.id();
    #[cfg(unix)]
    signal_group(pid, libc::SIGTERM);
    let deadline = Instant::now() + GRACE_TIMEOUT;
    while Instant::now() < deadline {
        match child.try_wait() {
            Ok(Some(_)) => {
                close_job(process);
                return;
            }
            Ok(None) => thread::sleep(Duration::from_millis(40)),
            Err(_) => break,
        }
    }
    force_kill(pid, process);
    let kill_deadline = Instant::now() + Duration::from_secs(2);
    while Instant::now() < kill_deadline {
        match child.try_wait() {
            Ok(Some(_)) => break,
            _ => thread::sleep(Duration::from_millis(40)),
        }
    }
    close_job(process);
}

#[cfg(unix)]
fn signal_group(pid: u32, signal: i32) {
    if pid == 0 {
        return;
    }
    unsafe {
        libc::kill(-(pid as i32), signal);
    }
}

#[cfg(not(unix))]
fn force_kill(pid: u32, process: &BackendProcess) {
    if !terminate_job(process.job) {
        terminate_tree(pid);
    }
}

#[cfg(unix)]
fn force_kill(pid: u32, _process: &BackendProcess) {
    signal_group(pid, libc::SIGKILL);
}

#[cfg(windows)]
fn close_job(process: &mut BackendProcess) {
    if process.job != 0 {
        unsafe {
            CloseHandle(process.job);
        }
        process.job = 0;
    }
}

#[cfg(not(windows))]
fn close_job(_process: &mut BackendProcess) {}

#[cfg(windows)]
fn assign_job(child: &Child) -> Result<isize, String> {
    use std::os::windows::io::AsRawHandle;
    unsafe {
        let job = CreateJobObjectW(std::ptr::null(), std::ptr::null());
        if job == 0 {
            return Err(format!(
                "CreateJobObjectW failed (error {})",
                GetLastError()
            ));
        }
        let mut info = JobObjectExtendedLimitInformation {
            basic_limit_information: JobObjectBasicLimitInformation {
                per_process_user_time: 0,
                per_job_user_time: 0,
                limit_flags: JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
                minimum_working_set: 0,
                maximum_working_set: 0,
                active_process_limit: 0,
                affinity: 0,
                priority_class: 0,
                scheduling_class: 0,
            },
            io_info: IoCounters {
                read_operation_count: 0,
                write_operation_count: 0,
                other_operation_count: 0,
                read_transfer_count: 0,
                write_transfer_count: 0,
                other_transfer_count: 0,
            },
            process_memory_limit: 0,
            job_memory_limit: 0,
            peak_process_memory_used: 0,
            peak_job_memory_used: 0,
        };
        if SetInformationJobObject(
            job,
            JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            &mut info as *mut _ as *const _,
            std::mem::size_of::<JobObjectExtendedLimitInformation>() as u32,
        ) == 0
        {
            let err = GetLastError();
            CloseHandle(job);
            return Err(format!(
                "SetInformationJobObject(JobObjectExtendedLimitInformation) failed (error {err})"
            ));
        }
        if AssignProcessToJobObject(job, child.as_raw_handle() as isize) == 0 {
            let err = GetLastError();
            CloseHandle(job);
            return Err(format!("AssignProcessToJobObject failed (error {err})"));
        }
        Ok(job)
    }
}

#[cfg(windows)]
fn terminate_job(job: isize) -> bool {
    if job == 0 {
        return false;
    }
    unsafe { TerminateJobObject(job, 1) != 0 }
}

#[cfg(windows)]
fn terminate_tree(root: u32) {
    unsafe {
        let snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if snap == 0 || snap == -1 {
            terminate_pid(root);
            return;
        }
        let mut entry = ProcessEntry32W {
            size: std::mem::size_of::<ProcessEntry32W>() as u32,
            cnt_usage: 0,
            process_id: 0,
            default_heap_id: 0,
            module_id: 0,
            cnt_threads: 0,
            parent_process_id: 0,
            pri_class_base: 0,
            flags: 0,
            exe_file: [0; 260],
        };
        let mut rows = Vec::new();
        if Process32FirstW(snap, &mut entry) != 0 {
            loop {
                rows.push((entry.process_id, entry.parent_process_id));
                if Process32NextW(snap, &mut entry) == 0 {
                    break;
                }
            }
        }
        CloseHandle(snap);
        let mut kill = vec![root];
        let mut grew = true;
        while grew {
            grew = false;
            for (pid, parent) in &rows {
                if kill.contains(parent) && !kill.contains(pid) {
                    kill.push(*pid);
                    grew = true;
                }
            }
        }
        for pid in kill.into_iter().rev() {
            terminate_pid(pid);
        }
    }
}

#[cfg(windows)]
fn terminate_pid(pid: u32) {
    unsafe {
        let handle = OpenProcess(PROCESS_TERMINATE, 0, pid);
        if handle != 0 {
            TerminateProcess(handle, 1);
            CloseHandle(handle);
        }
    }
}

#[cfg(windows)]
const JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE: u32 = 0x2000;
#[cfg(windows)]
const JOB_OBJECT_EXTENDED_LIMIT_INFORMATION: i32 = 9;
#[cfg(windows)]
const TH32CS_SNAPPROCESS: u32 = 0x0000_0002;
#[cfg(windows)]
const PROCESS_TERMINATE: u32 = 0x0001;

#[cfg(windows)]
#[repr(C)]
struct JobObjectBasicLimitInformation {
    per_process_user_time: i64,
    per_job_user_time: i64,
    limit_flags: u32,
    minimum_working_set: usize,
    maximum_working_set: usize,
    active_process_limit: u32,
    affinity: usize,
    priority_class: u32,
    scheduling_class: u32,
}

#[cfg(windows)]
#[repr(C)]
struct IoCounters {
    read_operation_count: u64,
    write_operation_count: u64,
    other_operation_count: u64,
    read_transfer_count: u64,
    write_transfer_count: u64,
    other_transfer_count: u64,
}

#[cfg(windows)]
#[repr(C)]
struct JobObjectExtendedLimitInformation {
    basic_limit_information: JobObjectBasicLimitInformation,
    io_info: IoCounters,
    process_memory_limit: usize,
    job_memory_limit: usize,
    peak_process_memory_used: usize,
    peak_job_memory_used: usize,
}

#[cfg(windows)]
#[repr(C)]
struct ProcessEntry32W {
    size: u32,
    cnt_usage: u32,
    process_id: u32,
    default_heap_id: usize,
    module_id: u32,
    cnt_threads: u32,
    parent_process_id: u32,
    pri_class_base: i32,
    flags: u32,
    exe_file: [u16; 260],
}

#[cfg(windows)]
#[link(name = "kernel32")]
extern "system" {
    fn CreateJobObjectW(attrs: *const u8, name: *const u16) -> isize;
    fn SetInformationJobObject(job: isize, class: i32, info: *const u8, len: u32) -> i32;
    fn AssignProcessToJobObject(job: isize, process: isize) -> i32;
    fn TerminateJobObject(job: isize, exit_code: u32) -> i32;
    fn CloseHandle(handle: isize) -> i32;
    fn GetLastError() -> u32;
    fn CreateToolhelp32Snapshot(flags: u32, pid: u32) -> isize;
    fn Process32FirstW(snap: isize, entry: *mut ProcessEntry32W) -> i32;
    fn Process32NextW(snap: isize, entry: *mut ProcessEntry32W) -> i32;
    fn OpenProcess(access: u32, inherit: i32, pid: u32) -> isize;
    fn TerminateProcess(process: isize, exit_code: u32) -> i32;
}

#[cfg(test)]
mod tests {
    use super::{base64url, reject_token_in_argv};
    use std::process::Command;

    #[test]
    fn token_encoding_uses_32_bytes() {
        let encoded = base64url(&[0u8; 32]);
        assert_eq!(encoded.len(), 43);
        assert!(encoded
            .chars()
            .all(|ch| ch.is_ascii_alphanumeric() || ch == '-' || ch == '_'));
    }

    #[test]
    fn rejects_token_in_argv() {
        let token = "secret-session-token-123456";
        let mut bad = Command::new("echo");
        bad.arg(token);
        assert!(reject_token_in_argv(&bad, token).is_err());

        let mut good = Command::new("echo");
        good.arg("--safe");
        good.env("HERETIC_STUDIO_TOKEN", token);
        assert!(reject_token_in_argv(&good, token).is_ok());
    }

    #[cfg(windows)]
    #[test]
    fn windows_job_terminates_child_when_last_handle_closes() {
        use super::{assign_job, close_job, BackendProcess};
        use std::io::{BufRead, BufReader};
        use std::process::Stdio;
        use std::sync::mpsc;
        use std::time::{Duration, Instant};

        let mut child = Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "sidecar::tests::windows_job_child_fixture",
                "--nocapture",
            ])
            .env("HERETIC_TEST_WAIT_FOR_JOB", "1")
            .stdout(Stdio::piped())
            .spawn()
            .unwrap();
        let job = match assign_job(&child) {
            Ok(job) => job,
            Err(error) => {
                let _ = child.kill();
                let _ = child.wait();
                panic!("{error}");
            }
        };
        let stdout = child.stdout.take().unwrap();
        let (ready, handshake) = mpsc::channel();
        std::thread::spawn(move || {
            for line in BufReader::new(stdout).lines().map_while(Result::ok) {
                if line == "job-fixture-ready" {
                    let _ = ready.send(());
                }
            }
        });
        let mut process = BackendProcess {
            child: Some(child),
            job,
        };
        handshake
            .recv_timeout(Duration::from_secs(5))
            .expect("test child did not report readiness");
        close_job(&mut process);
        let mut child = process.child.take().unwrap();
        let until = Instant::now() + Duration::from_secs(5);
        while Instant::now() < until {
            if let Ok(Some(_)) = child.try_wait() {
                return;
            }
            std::thread::sleep(Duration::from_millis(20));
        }
        let _ = child.kill();
        let _ = child.wait();
        panic!("test child survived closing the Job Object");
    }

    #[cfg(windows)]
    #[test]
    fn windows_job_child_fixture() {
        if std::env::var_os("HERETIC_TEST_WAIT_FOR_JOB").is_some() {
            println!("job-fixture-ready");
            std::thread::sleep(std::time::Duration::from_secs(30));
        }
    }
}
