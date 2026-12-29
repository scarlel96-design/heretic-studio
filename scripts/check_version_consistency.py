"""Single-source-of-truth version consistency checker and release promotion simulator.

Verifies that all active release artifacts, manifests, UI strings, and Cargo/npm/Python
packages match the root `VERSION` file. Legacy historical files (`installer/setup_app.py`
0.3.2, root `heretic_studio.html` 0.3.1, `RELEASE_NOTES.md`) are intentionally excluded
from active release checks and documented separately.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PRERELEASE_RE = re.compile(r"\b\d+\.\d+\.\d+-(?:rc|alpha|beta|dev|pre)[0-9A-Za-z.-]*\b", re.IGNORECASE)


def read_canonical_version(root: Path) -> str:
    ver_file = root / "VERSION"
    if not ver_file.is_file():
        raise ValueError(f"Missing canonical VERSION file at {ver_file}")
    version = ver_file.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?", version):
        raise ValueError(f"Invalid semantic version in VERSION: {version!r}")
    return version


def _check_regex_file(path: Path, pattern: str, expected: str, label: str, errors: list[str]) -> None:
    if not path.is_file():
        errors.append(f"{label}: missing file {path}")
        return
    text = path.read_text(encoding="utf-8")
    matches = re.findall(pattern, text)
    if not matches:
        errors.append(f"{label}: pattern not found in {path.name}")
        return
    bad = sorted({m for m in matches if m != expected})
    if bad:
        errors.append(f"{label}: expected {expected!r}, found {bad}")


def check_consistency(root: Path, require_release: bool = False) -> tuple[str, list[str]]:
    expected = read_canonical_version(root)
    errors: list[str] = []

    if require_release and PRERELEASE_RE.search(expected):
        errors.append(f"VERSION: pre-release suffix not allowed for final release: {expected!r}")

    # JSON manifests
    for rel, key_path in (
        ("src-tauri/tauri.conf.json", ("version",)),
        ("installer-bootstrapper/tauri.conf.json", ("version",)),
        ("frontend/package.json", ("version",)),
        ("frontend/package-lock.json", ("version",)),
        ("frontend/package-lock.json", ("packages", "", "version")),
    ):
        p = root / rel
        if not p.is_file():
            errors.append(f"{rel}: missing file")
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        cur = data
        for k in key_path:
            cur = cur.get(k) if isinstance(cur, dict) else None
        if cur != expected:
            errors.append(f"{rel} ({'.'.join(key_path)}): expected {expected!r}, found {cur!r}")

    # Regex-checked source files
    checks = [
        ("backend/__init__.py", r'APP_VERSION\s*=\s*"([^"]+)"', "backend/__init__.py"),
        ("src-tauri/Cargo.toml", r'(?m)^version\s*=\s*"([^"]+)"', "src-tauri/Cargo.toml"),
        ("installer-bootstrapper/Cargo.toml", r'(?m)^version\s*=\s*"([^"]+)"', "installer-bootstrapper/Cargo.toml"),
        ("frontend/src/TitleBar.tsx", r'titlebar-version">v([^<]+)<', "frontend/src/TitleBar.tsx"),
        ("frontend/src/features/setup/setup.ts", r'const APP_VERSION\s*=\s*"([^"]+)"', "frontend/src/features/setup/setup.ts (const)"),
        ("frontend/src/features/setup/setup.ts", r'\(v(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)\)', "frontend/src/features/setup/setup.ts (notices)"),
        ("frontend/src/features/setup/setup.ts", r'Heretic Studio v(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)', "frontend/src/features/setup/setup.ts (complete)"),
        ("frontend/src/features/setup/setup_ui.html", r'id="product-ver">v([^<]+)<', "frontend/src/features/setup/setup_ui.html"),
        ("frontend/src/features/studio/studio.ts", r"const APP_VERSION\s*=\s*'([^']+)'", "frontend/src/features/studio/studio.ts"),
        ("frontend/src/features/studio/heretic_studio.html", r'Heretic Studio\s*[—-]\s*v([^<\s]+)', "frontend/src/features/studio/heretic_studio.html (title)"),
        ("frontend/src/features/studio/heretic_studio.html", r'id="upd-app-ver"[^>]*>v([^<]+)<', "frontend/src/features/studio/heretic_studio.html (updater)"),
        ("frontend/src/features/studio/heretic_studio.html", r'\[READY\] Heretic Studio v([^<\s]+)', "frontend/src/features/studio/heretic_studio.html (console)"),
    ]
    for rel, pat, label in checks:
        _check_regex_file(root / rel, pat, expected, label, errors)

    # Ensure Cargo.lock package entries for our own crates match VERSION
    for lock_rel, pkg_name in (
        ("src-tauri/Cargo.lock", "heretic-studio"),
        ("installer-bootstrapper/Cargo.lock", "heretic-studio-installer"),
    ):
        lp = root / lock_rel
        if lp.is_file():
            text = lp.read_text(encoding="utf-8")
            m = re.search(rf'name = "{re.escape(pkg_name)}"\r?\nversion = "([^"]+)"', text)
            if not m or m.group(1) != expected:
                errors.append(f"{lock_rel} ({pkg_name}): expected {expected!r}, found {m.group(1) if m else None!r}")

    # Ensure CI workflow does not hardcode an RC version in artifact staging
    wf = root / ".github/workflows/tauri-shell.yml"
    if wf.is_file():
        wf_text = wf.read_text(encoding="utf-8")
        if re.search(r"Heretic Studio_\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?_x64-installer\.exe", wf_text):
            errors.append(".github/workflows/tauri-shell.yml: hardcoded version in installer filename")

    # Ensure installer-bootstrapper/src/main.rs uses env!("CARGO_PKG_VERSION")
    main_rs = root / "installer-bootstrapper/src/main.rs"
    if main_rs.is_file() and 'env!("CARGO_PKG_VERSION")' not in main_rs.read_text(encoding="utf-8"):
        errors.append('installer-bootstrapper/src/main.rs: APP_VERSION must reference env!("CARGO_PKG_VERSION")')

    if require_release:
        for rel in (
            "VERSION",
            "backend/__init__.py",
            "src-tauri/tauri.conf.json",
            "src-tauri/Cargo.toml",
            "installer-bootstrapper/tauri.conf.json",
            "installer-bootstrapper/Cargo.toml",
            "frontend/package.json",
            "frontend/src/TitleBar.tsx",
            "frontend/src/features/setup/setup.ts",
            "frontend/src/features/setup/setup_ui.html",
            "frontend/src/features/studio/studio.ts",
            "frontend/src/features/studio/heretic_studio.html",
        ):
            p = root / rel
            if p.is_file() and PRERELEASE_RE.search(p.read_text(encoding="utf-8")):
                errors.append(f"{rel}: residual pre-release suffix found under --require-release")

    return expected, errors


def promote_version_in_tree(root: Path, target_version: str) -> None:
    """Update all active release files in `root` from current VERSION to `target_version`."""
    current = read_canonical_version(root)
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?", target_version):
        raise ValueError(f"Invalid target version: {target_version!r}")

    targets = [
        "VERSION",
        "backend/__init__.py",
        "src-tauri/tauri.conf.json",
        "src-tauri/Cargo.toml",
        "src-tauri/Cargo.lock",
        "installer-bootstrapper/tauri.conf.json",
        "installer-bootstrapper/Cargo.toml",
        "installer-bootstrapper/Cargo.lock",
        "frontend/package.json",
        "frontend/package-lock.json",
        "frontend/src/TitleBar.tsx",
        "frontend/src/features/setup/setup.ts",
        "frontend/src/features/setup/setup_ui.html",
        "frontend/src/features/studio/studio.ts",
        "frontend/src/features/studio/heretic_studio.html",
    ]
    for rel in targets:
        p = root / rel
        if p.is_file():
            raw = p.read_text(encoding="utf-8")
            updated = raw.replace(current, target_version)
            p.write_text(updated, encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument("--require-release", action="store_true", help="Fail if any pre-release suffix remains")
    parser.add_argument("--promote-to", default="", help="Promote all active release files in --root to this version")
    args = parser.parse_args()

    root = args.root.resolve()
    try:
        if args.promote_to:
            promote_version_in_tree(root, args.promote_to.strip())
        version, errors = check_consistency(root, require_release=args.require_release)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Version consistency check error: {exc}", file=sys.stderr)
        return 1

    if errors:
        print(f"Version consistency FAILED (canonical VERSION={version}):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    mode = "release" if args.require_release else "active"
    print(f"VERSION_CONSISTENCY_OK version={version} mode={mode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
