import { useEffect, useState, type MouseEvent } from "react";

async function withWindow(run: (win: import("@tauri-apps/api/window").Window) => Promise<void>): Promise<void> {
  if (!("__TAURI_INTERNALS__" in window)) return;
  const { getCurrentWindow } = await import("@tauri-apps/api/window");
  await run(getCurrentWindow());
}

export function TitleBar() {
  const [maximized, setMaximized] = useState(false);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => document.documentElement.classList.toggle("reduce-motion", media.matches);
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, []);

  async function toggleMaximize(): Promise<void> {
    await withWindow(async (win) => {
      await win.toggleMaximize();
    });
    setMaximized((value) => !value);
  }

  function onDragMouseDown(event: MouseEvent<HTMLDivElement>): void {
    if (event.button !== 0) return;
    if (event.detail >= 2) {
      void toggleMaximize();
      return;
    }
    void withWindow(async (win) => {
      await win.startDragging();
    });
  }

  return (
    <header className="titlebar">
      <div className="titlebar-drag" onMouseDown={onDragMouseDown}>
        <svg className="titlebar-mark" viewBox="0 0 32 32" aria-hidden="true">
          <rect width="32" height="32" rx="8" fill="currentColor" />
          <path fill="#fff" d="M7 7h5v6.5h8V7h5v18h-5v-6.5h-8V25H7z" />
        </svg>
        <span className="titlebar-product">Heretic Studio</span>
        <span className="titlebar-version">v0.4.0-rc.1</span>
      </div>
      <div className="titlebar-controls" role="group" aria-label="Window controls">
        <button
          id="shell-minimize"
          type="button"
          className="win-btn"
          aria-label="Minimize"
          title="Minimize"
          onClick={() => {
            void withWindow(async (win) => {
              await win.minimize();
            });
          }}
        >
          —
        </button>
        <button
          id="shell-maximize"
          type="button"
          className="win-btn"
          aria-label="Maximize or restore"
          title={maximized ? "Restore" : "Maximize"}
          onClick={() => {
            void toggleMaximize();
          }}
        >
          {maximized ? "❐" : "□"}
        </button>
        <button
          id="shell-close"
          type="button"
          className="win-btn win-btn-close"
          aria-label="Close"
          title="Close"
          onClick={() => {
            void withWindow(async (win) => {
              await win.close();
            });
          }}
        >
          ×
        </button>
      </div>
    </header>
  );
}
