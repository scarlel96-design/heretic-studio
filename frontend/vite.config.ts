import { createReadStream } from "node:fs";
import { cpSync, mkdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import type { Connect, Plugin } from "vite";
import { defineConfig } from "vite";

const frontendRoot = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(frontendRoot, "..");
const localeNames = [
  "en.json",
  "ko-KR.json",
  "ja.json",
  "zh-CN.json",
  "de.json",
  "es.json",
  "fr.json",
  "pt-BR.json",
];

function sendFile(res: Connect.ServerResponse, filePath: string, contentType: string): void {
  res.statusCode = 200;
  res.setHeader("Content-Type", contentType);
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Content-Type-Options", "nosniff");
  createReadStream(filePath).pipe(res);
}

function shellAssets(): Plugin {
  const localesDir = path.join(repoRoot, "locales");

  const attach: Connect.NextHandleFunction = (req, res, next) => {
    const pathname = decodeURIComponent((req.url || "/").split("?")[0]);
    if (pathname === "/favicon.ico") {
      res.statusCode = 204;
      res.end();
      return;
    }
    if (pathname.startsWith("/locales/")) {
      const name = pathname.slice("/locales/".length);
      if (localeNames.includes(name)) {
        sendFile(res, path.join(localesDir, name), "application/json; charset=utf-8");
        return;
      }
    }
    next();
  };

  return {
    name: "heretic-shell-assets",
    configureServer(server) {
      server.middlewares.use(attach);
    },
    configurePreviewServer(server) {
      server.middlewares.use(attach);
    },
    closeBundle() {
      const dist = path.join(frontendRoot, "dist");
      mkdirSync(path.join(dist, "locales"), { recursive: true });
      for (const name of localeNames) {
        cpSync(path.join(localesDir, name), path.join(dist, "locales", name));
      }
    },
  };
}

export default defineConfig({
  plugins: [react(), shellAssets()],
  build: {
    rollupOptions: {
      input: {
        main: path.join(frontendRoot, "index.html"),
        studio: path.join(frontendRoot, "src", "features", "studio", "heretic_studio.html"),
        setup: path.join(frontendRoot, "src", "features", "setup", "setup_ui.html"),
      },
    },
  },
  server: {
    host: "127.0.0.1",
    port: 1420,
    strictPort: true,
    fs: { allow: [repoRoot] },
  },
  preview: {
    host: "127.0.0.1",
    port: 1420,
    strictPort: true,
  },
});
