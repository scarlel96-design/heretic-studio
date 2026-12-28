//! Tauri v2 shell. Python is started and stopped only from `sidecar`.

mod sidecar;

use std::sync::Mutex;

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let launched = sidecar::launch();
    let (base_url, token, process, error) = match launched {
        Ok(session) => (session.base_url, session.token, Some(session.process), String::new()),
        Err(message) => {
            eprintln!("Heretic Studio backend error: {message}");
            (String::new(), String::new(), None, message)
        }
    };
    let session_json = serde_json::json!({
        "baseUrl": base_url,
        "token": token,
        "error": error,
    })
    .to_string();
    let process = Mutex::new(process);

    tauri::Builder::default()
        .setup(move |app| {
            let script = format!("window.__HERETIC_SESSION__ = {session_json};");
            tauri::WebviewWindowBuilder::new(app, "main", tauri::WebviewUrl::App("index.html".into()))
                .title("Heretic Studio")
                .inner_size(1280.0, 820.0)
                .min_inner_size(390.0, 640.0)
                .resizable(true)
                .decorations(false)
                .initialization_script(script)
                .build()?;
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("failed to build Heretic Studio")
        .run(move |_app, event| {
            if matches!(event, tauri::RunEvent::Exit) {
                if let Ok(mut slot) = process.lock() {
                    slot.take();
                }
            }
        });
}
