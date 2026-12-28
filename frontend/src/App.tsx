import { useEffect, useState } from "react";
import { SetupView } from "./features/setup/SetupView";
import { StudioView } from "./features/studio/StudioView";
import { LOCALE_FILES, loadLocalePacks } from "./locales";
import { readSession } from "./session";
import { TitleBar } from "./TitleBar";

function currentView(): "studio" | "setup" {
  return window.location.hash === "#setup" ? "setup" : "studio";
}

export function App() {
  const [view, setView] = useState(currentView);
  const [localeCount, setLocaleCount] = useState(0);
  const session = readSession();
  const backendReady = session.baseUrl.startsWith("http://127.0.0.1") && session.token.length > 0;
  const backendStatus = session.error ? "error" : backendReady ? "ready" : "preview";

  useEffect(() => {
    const onHash = () => setView(currentView());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    let cancelled = false;
    loadLocalePacks()
      .then((packs) => {
        if (!cancelled) setLocaleCount(Object.keys(packs).length);
      })
      .catch(() => {
        if (!cancelled) setLocaleCount(0);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div
      className="shell"
      data-locale-count={localeCount}
      data-locale-expected={LOCALE_FILES.length}
      data-locale-source="locales"
      data-backend={backendStatus}
    >
      <TitleBar />
      {backendStatus === "error" && (
        <div className="backend-startup-error" role="alert">Local backend did not start. Restart Heretic Studio to try again.</div>
      )}
      {view === "setup" ? <SetupView /> : <StudioView />}
    </div>
  );
}
