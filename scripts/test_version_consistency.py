"""Regression tests for single-source version consistency and 0.4.0 promotion simulation."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.check_version_consistency import (
    REPO_ROOT,
    check_consistency,
    promote_version_in_tree,
)

ACTIVE_FILES = [
    "VERSION",
    "backend/__init__.py",
    "src-tauri/tauri.conf.json",
    "src-tauri/Cargo.toml",
    "src-tauri/Cargo.lock",
    "installer-bootstrapper/tauri.conf.json",
    "installer-bootstrapper/Cargo.toml",
    "installer-bootstrapper/Cargo.lock",
    "installer-bootstrapper/src/main.rs",
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/src/TitleBar.tsx",
    "frontend/src/features/setup/setup.ts",
    "frontend/src/features/setup/setup_ui.html",
    "frontend/src/features/studio/studio.ts",
    "frontend/src/features/studio/heretic_studio.html",
    ".github/workflows/tauri-shell.yml",
]


class TestVersionConsistency(unittest.TestCase):
    def _clone_subset(self, tmpdir: Path) -> Path:
        for rel in ACTIVE_FILES:
            src = REPO_ROOT / rel
            if src.is_file():
                dst = tmpdir / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        return tmpdir

    def test_current_repo_is_consistent_and_keeps_rc_until_owner_approval(self):
        version, errors = check_consistency(REPO_ROOT, require_release=False)
        self.assertEqual(errors, [])
        self.assertEqual(version, "0.4.0-rc.1")

        # Pre-release check must reject -rc.1 when --require-release is enforced
        _, rel_errors = check_consistency(REPO_ROOT, require_release=True)
        self.assertTrue(rel_errors, "Expected --require-release to flag 0.4.0-rc.1")

    def test_mismatch_is_detected(self):
        with tempfile.TemporaryDirectory(prefix="hs-ver-mismatch-") as tmp:
            root = self._clone_subset(Path(tmp))
            (root / "backend/__init__.py").write_text('APP_VERSION = "0.3.9"\n', encoding="utf-8")
            _, errors = check_consistency(root, require_release=False)
            self.assertTrue(any("backend/__init__.py" in e for e in errors))

    def test_simulated_promotion_to_0_4_0_passes_release_gate(self):
        with tempfile.TemporaryDirectory(prefix="hs-ver-promote-") as tmp:
            root = self._clone_subset(Path(tmp))
            promote_version_in_tree(root, "0.4.0")
            version, errors = check_consistency(root, require_release=True)
            self.assertEqual(version, "0.4.0")
            self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
