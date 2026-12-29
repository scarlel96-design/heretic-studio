# Heretic Studio v0.4.0 — Release Rollback Plan

## 1. Rollback Triggers
Initiate immediate rollback if any of the following occur after publishing `v0.4.0`:
- P0 security issue (authentication bypass, token leakage, path traversal, arbitrary command execution, or user data loss).
- P1 crash or launch failure on a supported OS (`Windows x86_64`, `Linux x86_64`, `macOS arm64`) affecting installer, sidecar startup, or process cleanup.
- Artifact SHA-256 mismatch or architecture mismatch on GitHub Release assets.

## 2. Immediate Containment (GitHub Release & Tags)
1. Mark the affected GitHub Release `v0.4.0` as **Pre-release** or delete the release draft/published release (`gh release delete v0.4.0 --yes`) so automated downloaders stop pulling broken binaries.
2. Quarantine affected artifact checksums in a security/release advisory note explaining why `v0.4.0` was withdrawn.
3. Keep the last known stable release (`v0.3.1` at `main@d60dfb26b613250b07f5a0a1cc3e37da...`) marked as **Latest**.
4. Do **not** force-push or rewrite `main` history; instead, revert the merge commit on `main` via `git revert -m 1 <merge_sha>` and push a clean hotfix branch for review.

## 3. User Downgrade & Local Cleanup Steps
- **Windows**: Uninstall `Heretic Studio` via Settings → Apps (or run `%LOCALAPPDATA%\Heretic Studio\uninstall.exe`), verify no `heretic-studio*` processes remain, then install the prior verified release.
- **Linux (`.deb`)**: `sudo apt purge heretic-studio` and verify `/usr/bin/heretic-studio` and `/usr/bin/heretic-studio-backend` are removed.
- **macOS (`.app`)**: Quit Heretic Studio, move `/Applications/Heretic Studio.app` to Trash, and restore the prior `.dmg` build.
- **User Data Preservation**: `~/.heretic_studio` (saved manifests and encrypted secret vault) is isolated from application binaries and is preserved unless explicitly removed by the user.

## 4. Recovery & Re-release Gate
Before issuing `v0.4.1`:
1. Add a failing regression test reproducing the root cause.
2. Pass full 3-OS GitHub Actions CI (`check` + `bundle (windows-x86_64)` + `bundle (linux-x86_64)` + `bundle (macos-arm64)` with runtime verification).
3. Regenerate and verify `SHA256SUMS.txt` from the single release HEAD commit.
