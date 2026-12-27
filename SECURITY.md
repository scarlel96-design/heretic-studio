# Heretic Studio Security Posture

Heretic Studio inherits **AGPL-3.0-or-later** from upstream `p-e-w/heretic`.

## Local API & IPC Hardening
- **Loopback only**: The local FastAPI bridge binds strictly to `127.0.0.1` (never `0.0.0.0`).
- **Per-session Bearer auth**: Every mutating and sensitive endpoint (`/api/config/validate`, `/api/jobs/*`, `/api/manifest`, `/api/secrets`) requires a cryptographically secure per-session token generated via `secrets.token_urlsafe(32)` and verified in constant time with `secrets.compare_digest`.
- **DNS rebinding & CORS defense**: `HostValidationMiddleware` rejects non-loopback `Host` headers, and CORS is restricted to `127.0.0.1` / `localhost` with `allow_credentials=False`.
- **Security headers**: Responses include `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and `Permissions-Policy`.

## Encryption at Rest
- Optional tokens (such as Hugging Face or GitHub tokens) are **never** stored in plaintext JSON, TOML, or browser `localStorage`.
- Primary storage uses the OS native keyring (`keyring`).
- When no OS keyring is available, `EncryptedFileVault` uses the audited **`cryptography`** library (`Scrypt` KDF with random 16-byte salt + `AES-256-GCM` with random 12-byte nonce per write), written atomically with `0o600` POSIX permissions.
- No custom/home-rolled or pre-alpha cryptography is used anywhere.

## Input, Subprocess & Path Safety
- Strict Pydantic v2 schemas reject unknown keys, disallowed shell metacharacters, and incompatible Heretic v1.x configuration keys.
- Subprocesses execute via strict `argv` list with `shell=False` only.
- File writes pass through `resolve_safe_path()` (`Path.resolve().is_relative_to(...)`) to block path traversal, and use atomic temp-file replacement (`os.replace`) with restricted permissions.
- Frontend DOM rendering escapes dynamic values and avoids unsafe HTML injection.

## Log Redaction & Update Safety
- SSE log streams and in-memory log buffers redact `hf_...`, `ghp_...`, `github_pat_...`, and `Authorization: Bearer ...` values before emission.
- API error handlers suppress raw stack traces and internal paths.
- Update checks use HTTPS-only GitHub REST API requests with timeouts, response size limits (`1 MiB`), and disabled auto-redirects; downloaded artifacts can be verified with `verify_sha256_digest()`. Remote code is never executed automatically.

## Vulnerability Reporting
If you discover a security issue in this fork's GUI/backend layer, please open a private security advisory on `scarlel96-design/heretic` (or report privately before posting public exploit details).
