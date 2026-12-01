use tauri_plugin_shell::ShellExt;
use tauri_plugin_shell::process::CommandEvent;
use tauri::Manager;

pub fn kill_all_backend_processes() {
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        
        let _ = std::process::Command::new("taskkill")
            .args(["/F", "/T", "/IM", "sth-backend-x86_64-pc-windows-msvc.exe"])
            .creation_flags(CREATE_NO_WINDOW)
            .output();

        let _ = std::process::Command::new("taskkill")
            .args(["/F", "/T", "/IM", "sth-backend.exe"])
            .creation_flags(CREATE_NO_WINDOW)
            .output();

        let _ = std::process::Command::new("taskkill")
            .args(["/F", "/T", "/IM", "minio.exe"])
            .creation_flags(CREATE_NO_WINDOW)
            .output();
    }
}

fn ensure_minio_started(exe_dir: &Option<std::path::PathBuf>) {
    // Skip if MinIO is already listening on 127.0.0.1:9000
    if std::net::TcpStream::connect_timeout(
        &std::net::SocketAddr::from(([127, 0, 0, 1], 9000)),
        std::time::Duration::from_millis(250),
    )
    .is_ok()
    {
        return;
    }

    #[cfg(target_os = "windows")]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;

        let mut candidates = Vec::new();
        if let Some(ref dir) = exe_dir {
            candidates.push(dir.join("bin").join("minio.exe"));
            candidates.push(dir.join("minio.exe"));
        }
        if let Ok(local_app_data) = std::env::var("LOCALAPPDATA") {
            let inst_dir = std::path::PathBuf::from(local_app_data).join("Guage management software");
            candidates.push(inst_dir.join("bin").join("minio.exe"));
            candidates.push(inst_dir.join("minio.exe"));
        }

        for minio_exe in candidates {
            if minio_exe.is_file() {
                let data_dir = std::env::var("LOCALAPPDATA")
                    .map(|p| std::path::PathBuf::from(p).join("Guage management software").join("minio-data"))
                    .unwrap_or_else(|_| {
                        exe_dir
                            .clone()
                            .unwrap_or_else(|| std::path::PathBuf::from("."))
                            .join("minio-data")
                    });
                let _ = std::fs::create_dir_all(&data_dir);

                let mut cmd = std::process::Command::new(&minio_exe);
                cmd.args([
                    "server",
                    &data_dir.to_string_lossy(),
                    "--address",
                    ":9000",
                    "--console-address",
                    ":9001",
                ])
                .env("MINIO_ROOT_USER", "minioadmin")
                .env("MINIO_ROOT_PASSWORD", "minioadmin")
                .creation_flags(CREATE_NO_WINDOW)
                .stdout(std::process::Stdio::null())
                .stderr(std::process::Stdio::null());
                if cmd.spawn().is_ok() {
                    break;
                }
            }
        }
    }
}

struct BackendProcess(std::sync::Mutex<Option<tauri_plugin_shell::process::CommandChild>>);

impl Drop for BackendProcess {
    fn drop(&mut self) {
        if let Ok(mut child_opt) = self.0.lock() {
            if let Some(child) = child_opt.take() {
                let pid = child.pid();
                #[cfg(target_os = "windows")]
                {
                    use std::os::windows::process::CommandExt;
                    const CREATE_NO_WINDOW: u32 = 0x08000000;
                    let _ = std::process::Command::new("taskkill")
                        .args(["/F", "/T", "/PID", &pid.to_string()])
                        .creation_flags(CREATE_NO_WINDOW)
                        .output();
                }
                let _ = child.kill();
            }
        }
        kill_all_backend_processes();
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    // 1. Ensure any orphan backend process from a previous run/crash is killed on startup
    // so the COM port and HTTP port are completely free.
    kill_all_backend_processes();

    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .on_window_event(|window, event| {
            if window.label() == "main" {
                if let tauri::WindowEvent::CloseRequested { .. } = event {
                    // Force kill backend service process tree when main UI window is closed
                    kill_all_backend_processes();
                    let app_handle = window.app_handle().clone();
                    app_handle.exit(0);
                }
            }
        })
        .setup(|app| {
            if cfg!(debug_assertions) {
                app.handle().plugin(
                    tauri_plugin_log::Builder::default()
                        .level(log::LevelFilter::Info)
                        .build(),
                )?;
            }

            let exe_dir = std::env::current_exe()
                .ok()
                .and_then(|p| p.parent().map(|d| d.to_path_buf()));

            ensure_minio_started(&exe_dir);

            let mut spawned_sidecar = None;
            if let Ok(mut sidecar_command) = app.shell().sidecar("sth-backend") {
                if let Some(ref dir) = exe_dir {
                    sidecar_command = sidecar_command.current_dir(dir);
                }
                if let Ok((mut rx, child)) = sidecar_command.spawn() {
                    // Spawn async task to continuously read from stdout/stderr
                    // This is crucial to prevent the pipe buffer from filling up and blocking the Python backend
                    tauri::async_runtime::spawn(async move {
                        while let Some(event) = rx.recv().await {
                            match event {
                                CommandEvent::Stdout(_) | CommandEvent::Stderr(_) => {
                                    // Drop the bytes so Python's stdout doesn't block when full
                                }
                                _ => {}
                            }
                        }
                    });
                    spawned_sidecar = Some(child);
                }
            }

            if spawned_sidecar.is_none() {
                // Fallback: try launching sth-backend.exe from exe_dir or %LOCALAPPDATA%\Guage management software
                #[cfg(target_os = "windows")]
                {
                    use std::os::windows::process::CommandExt;
                    const CREATE_NO_WINDOW: u32 = 0x08000000;
                    let mut candidates = Vec::new();
                    if let Some(ref dir) = exe_dir {
                        candidates.push(dir.join("sth-backend.exe"));
                        candidates.push(dir.join("sth-backend-x86_64-pc-windows-msvc.exe"));
                        candidates.push(dir.join("bin").join("sth-backend.exe"));
                        candidates.push(dir.join("bin").join("sth-backend-x86_64-pc-windows-msvc.exe"));
                    }
                    if let Ok(local_app_data) = std::env::var("LOCALAPPDATA") {
                        let inst_dir = std::path::PathBuf::from(local_app_data).join("Guage management software");
                        candidates.push(inst_dir.join("sth-backend.exe"));
                        candidates.push(inst_dir.join("sth-backend-x86_64-pc-windows-msvc.exe"));
                    }
                    for cand in candidates {
                        if cand.is_file() {
                            let mut cmd = std::process::Command::new(&cand);
                            if let Some(parent) = cand.parent() {
                                cmd.current_dir(parent);
                            }
                            cmd.creation_flags(CREATE_NO_WINDOW)
                                .stdout(std::process::Stdio::null())
                                .stderr(std::process::Stdio::null());
                            if cmd.spawn().is_ok() {
                                break;
                            }
                        }
                    }
                }
            }

            // Manage the child process lifecycle so it is killed when Tauri exits
            app.manage(BackendProcess(std::sync::Mutex::new(spawned_sidecar)));

            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building tauri application");

    app.run(|_app_handle, event| match event {
        tauri::RunEvent::ExitRequested { .. } | tauri::RunEvent::Exit => {
            kill_all_backend_processes();
        }
        _ => {}
    });
}


