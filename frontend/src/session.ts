export interface StudioSession {
  baseUrl: string;
  token: string;
  error: string;
}

/** The shell receives only `{ baseUrl, token, error }` from the Rust host. */
export function readSession(): StudioSession {
  const raw = window.__HERETIC_SESSION__;
  if (!raw || typeof raw.baseUrl !== "string" || typeof raw.token !== "string") {
    return { baseUrl: "", token: "", error: "" };
  }
  return {
    baseUrl: raw.baseUrl,
    token: raw.token,
    error: typeof raw.error === "string" ? raw.error : "",
  };
}
