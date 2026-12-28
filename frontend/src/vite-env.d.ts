/// <reference types="vite/client" />

interface HereticSession {
  baseUrl: string;
  token: string;
}

interface Window {
  __HERETIC_SESSION__?: HereticSession;
}
