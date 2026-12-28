export interface StudioSession {
  baseUrl: string;
  token: string;
}

/** The shell receives only `{ baseUrl, token }` from the Rust host. */
export function readSession(): StudioSession {
  const raw = window.__HERETIC_SESSION__;
  if (!raw || typeof raw.baseUrl !== "string" || typeof raw.token !== "string") {
    return { baseUrl: "", token: "" };
  }
  return { baseUrl: raw.baseUrl, token: raw.token };
}
