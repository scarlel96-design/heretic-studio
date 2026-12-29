"""Automated unit, security, and i18n QA tests for Heretic Studio."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

GUI_ROOT = Path(__file__).resolve().parent.parent
if str(GUI_ROOT) not in sys.path:
    sys.path.insert(0, str(GUI_ROOT))

from backend import security  # noqa: E402
from backend.app import app  # noqa: E402
from backend.config_builder import build_argv, build_toml, detect_v1_keys  # noqa: E402
from backend.schemas import HereticConfigRequest  # noqa: E402
from backend.updater import UpdateChecker, _is_newer  # noqa: E402
from backend.vault import EncryptedFileVault  # noqa: E402

AUTH_HEADERS = {"Authorization": f"Bearer {security.SESSION_TOKEN}"}


def _flatten_keys(obj: dict, prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in obj.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(_flatten_keys(v, key))
        else:
            out[key] = str(v)
    return out


class TestI18nParityAndQA(unittest.TestCase):
    """Verify JSON syntax, exact key parity, and placeholder parity across locales."""

    def test_locales_key_and_placeholder_parity(self) -> None:
        locales_dir = GUI_ROOT / "locales"
        en_raw = json.loads((locales_dir / "en.json").read_text(encoding="utf-8"))
        en_flat = _flatten_keys(en_raw)
        placeholder_re = re.compile(r"\{[a-zA-Z0-9_]+\}")

        locale_files = sorted(f.name for f in locales_dir.glob("*.json") if f.name != "en.json")
        self.assertGreaterEqual(len(locale_files), 7, f"Expected >=7 non-English locales, got {locale_files}")
        for locale_file in locale_files:
            target_raw = json.loads((locales_dir / locale_file).read_text(encoding="utf-8"))
            target_flat = _flatten_keys(target_raw)
            missing = set(en_flat.keys()) - set(target_flat.keys())
            extra = set(target_flat.keys()) - set(en_flat.keys())
            self.assertEqual(missing, set(), f"{locale_file} missing keys: {sorted(missing)}")
            self.assertEqual(extra, set(), f"{locale_file} extra keys: {sorted(extra)}")
            for key, en_val in en_flat.items():
                t_val = target_flat[key]
                self.assertTrue(t_val.strip(), f"{locale_file} has empty value for {key}")
                self.assertEqual(
                    sorted(placeholder_re.findall(en_val)),
                    sorted(placeholder_re.findall(t_val)),
                    f"{locale_file} placeholder mismatch in {key}",
                )


class TestSecurityControls(unittest.TestCase):
    def test_constant_time_token_verify(self) -> None:
        self.assertTrue(security.verify_bearer_token(security.SESSION_TOKEN, security.SESSION_TOKEN))
        self.assertFalse(security.verify_bearer_token("wrong-token", security.SESSION_TOKEN))
        self.assertFalse(security.verify_bearer_token(None, security.SESSION_TOKEN))

    def test_path_traversal_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            self.assertTrue(security.resolve_safe_path(base, "reproduce.json").is_relative_to(base.resolve()))
            with self.assertRaises(ValueError):
                security.resolve_safe_path(base, "../../etc/passwd")

    def test_log_redaction(self) -> None:
        sample = (
            "HF=hf_AbCdEfGhIjKlMnOpQr "
            "GH=ghp_1234567890123456789012345 "
            "PAT=github_pat_12345678901234567890_abc "
            "Authorization: Bearer super_secret_token_xyz"
        )
        redacted = security.redact_secrets(sample)
        self.assertNotIn("hf_AbCdEfGhIjKlMnOpQr", redacted)
        self.assertNotIn("ghp_1234567890123456789012345", redacted)
        self.assertNotIn("github_pat_12345678901234567890_abc", redacted)
        self.assertNotIn("super_secret_token_xyz", redacted)

    def test_encrypted_vault_roundtrip_and_permissions(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            vault_path = Path(tmpdir) / "secrets.vault.json"
            vault = EncryptedFileVault(vault_path, passphrase="correct-horse-battery-staple")
            vault.set_secret("hf_token", "hf_RealSecretValue123456789")
            self.assertNotIn("hf_RealSecretValue123456789", vault_path.read_text(encoding="utf-8"))
            self.assertEqual(vault.get_secret("hf_token"), "hf_RealSecretValue123456789")
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(vault_path.stat().st_mode), 0o600)
            with self.assertRaises(ValueError):
                EncryptedFileVault(vault_path, passphrase="wrong-passphrase-value").get_secret("hf_token")

    def test_sha256_digest_verify(self) -> None:
        payload = b"heretic-release-artifact"
        self.assertTrue(security.verify_sha256_digest(payload, hashlib.sha256(payload).hexdigest()))
        self.assertFalse(security.verify_sha256_digest(payload, "0" * 64))


class TestConfigAndSafety(unittest.TestCase):
    def test_valid_v2_config_builds_toml_and_argv(self) -> None:
        cfg = HereticConfigRequest(
            model="Qwen/Qwen3-4B-Instruct-2507",
            preset="default",
            quantization="bnb_4bit",
            batch_size=8,
            n_trials=80,
            modifier="ARA",
            scorers=["BERTClassifier", "KLDivergence"],
        )
        toml_out = build_toml(cfg)
        argv_out = build_argv(cfg)
        self.assertIn('model = "Qwen/Qwen3-4B-Instruct-2507"', toml_out)
        self.assertIn("[[modifiers]]", toml_out)
        self.assertIn('plugin = "heretic.modifiers.ara.ARA"', toml_out)
        self.assertIn("[[scorers]]", toml_out)
        self.assertIn('plugin = "heretic.scorers.bert_classifier.BERTClassifier"', toml_out)
        self.assertIn("--model", argv_out)
        self.assertIn("--n-trials", argv_out)

    def test_windows_local_model_path_and_non_interactive_flags(self) -> None:
        cfg = HereticConfigRequest(
            model=r"C:\models\SmolLM2-135M",
            n_trials=2,
            n_startup_trials=2,
            checkpoint_action="restart",
            trial_index=0,
            model_action="save",
            save_directory=r"C:\tmp\heretic-out",
            export_strategy="merge",
        )
        argv_out = build_argv(cfg)
        self.assertIn("--model", argv_out)
        self.assertIn(r"C:\models\SmolLM2-135M", argv_out)
        self.assertIn("--checkpoint-action", argv_out)
        self.assertIn("--trial-index", argv_out)
        self.assertIn("--model-action", argv_out)
        self.assertIn("--save-directory", argv_out)
        self.assertIn("--export-strategy", argv_out)

    def test_shell_injection_characters_rejected(self) -> None:
        with self.assertRaises(ValueError):
            HereticConfigRequest(model="org/model; rm -rf /")

    def test_v1_incompatible_keys_detected(self) -> None:
        self.assertIn("good_prompts", detect_v1_keys('good_prompts = ["hi"]\n'))

    def test_semver_compare(self) -> None:
        self.assertTrue(_is_newer("v2.1.0", "2.0.0"))


class TestBackendAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_security_headers_present(self) -> None:
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Content-Security-Policy", resp.headers)
        self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(resp.headers.get("Referrer-Policy"), "no-referrer")

    def test_dns_rebinding_host_rejected(self) -> None:
        self.assertEqual(self.client.get("/api/health", headers={"Host": "evil.example.com"}).status_code, 400)

    def test_auth_required_on_sensitive_endpoints(self) -> None:
        self.assertEqual(self.client.get("/api/manifest").status_code, 401)
        self.assertEqual(self.client.get("/api/secrets").status_code, 401)

    def test_config_validate_flags_v1_keys(self) -> None:
        payload = {
            "config": {
                "model": "Qwen/Qwen3-4B-Instruct-2507",
                "preset": "default",
                "quantization": "none",
                "batch_size": 0,
                "n_trials": 100,
                "modifier": "ARA",
                "scorers": ["BERTClassifier", "KLDivergence"],
            },
            "raw_toml": 'refusal_markers = ["sorry"]\n',
        }
        resp = self.client.post("/api/config/validate", json=payload, headers=AUTH_HEADERS)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["valid"])

    def test_dry_run_job_redacts_secrets_in_sse_logs(self) -> None:
        payload = {
            "config": {
                "model": "Qwen/Qwen3-4B-Instruct-2507",
                "preset": "default",
                "quantization": "none",
                "batch_size": 0,
                "n_trials": 40,
                "modifier": "Abliteration",
                "scorers": ["KeywordRate", "KLDivergence"],
                "system_prompt": "Test token hf_SecretLeakToken1234567890",
            },
            "dry_run": True,
        }
        resp = self.client.post("/api/jobs/start", json=payload, headers=AUTH_HEADERS)
        self.assertEqual(resp.status_code, 200)
        job_id = resp.json()["job_id"]
        logs_resp = self.client.get(f"/api/jobs/{job_id}/logs", headers=AUTH_HEADERS)
        self.assertEqual(logs_resp.status_code, 200)
        self.assertNotIn("hf_SecretLeakToken1234567890", logs_resp.text)
        self.assertIn("hf_[REDACTED]", logs_resp.text)
        self.assertIn("event: done\ndata: completed", logs_resp.text)
        status_resp = self.client.get(f"/api/jobs/{job_id}", headers=AUTH_HEADERS)
        self.assertEqual(status_resp.status_code, 200)
        self.assertEqual(status_resp.json()["status"], "completed")
        self.assertEqual(status_resp.json()["exit_code"], 0)
        # Cancelling an already-completed job must return immediately without lock deadlock
        cancel_done = self.client.post(f"/api/jobs/{job_id}/cancel", headers=AUTH_HEADERS)
        self.assertEqual(cancel_done.status_code, 200)
        self.assertEqual(cancel_done.json()["status"], "completed")

    def test_jobs_endpoints_require_auth_and_distinguish_cancel_vs_failure(self) -> None:
        from backend.runner import JobManager

        sample_payload = {
            "config": {
                "model": "Qwen/Qwen3-4B-Instruct-2507",
                "preset": "default",
                "quantization": "none",
                "batch_size": 0,
                "n_trials": 20,
                "modifier": "ARA",
                "scorers": ["BERTClassifier", "KLDivergence"],
            },
            "dry_run": True,
        }
        # Unauthenticated requests must be rejected on all job endpoints
        self.assertEqual(self.client.post("/api/jobs/start", json=sample_payload).status_code, 401)
        self.assertEqual(self.client.get("/api/jobs/nonexistent").status_code, 401)
        self.assertEqual(self.client.post("/api/jobs/nonexistent/cancel").status_code, 401)
        self.assertEqual(self.client.get("/api/jobs/nonexistent/logs").status_code, 401)

        # Missing CLI on live run must fail cleanly (not hang, not cancelled)
        with patch("backend.runner.shutil.which", return_value=None):
            live_resp = self.client.post(
                "/api/jobs/start",
                json={**sample_payload, "dry_run": False},
                headers=AUTH_HEADERS,
            )
            self.assertEqual(live_resp.status_code, 200)
            body = live_resp.json()
            self.assertEqual(body["status"], "failed")
            self.assertEqual(body["exit_code"], 127)
            self.assertIn("heretic", body["error"])

        # Active subprocess cancellation must record status='cancelled' and clean up
        mgr = JobManager()
        sleep_argv = [sys.executable, "-c", "import time; print('tick', flush=True); time.sleep(30)"]
        with patch("backend.runner.shutil.which", return_value=sys.executable), patch(
            "backend.runner.build_argv", return_value=sleep_argv
        ):
            cfg = HereticConfigRequest(**sample_payload["config"])
            started = mgr.start_job(cfg, dry_run=False)
            self.assertEqual(started.status, "running")
            cancelled = mgr.cancel_job(started.job_id)
            self.assertEqual(cancelled.status, "cancelled")
            self.assertIsNotNone(cancelled.finished_at)
            stream_text = "".join(mgr.stream_logs(started.job_id))
            self.assertIn("event: done\ndata: cancelled", stream_text)

    def test_manifest_save_and_load_with_auth(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("backend.app.MANIFEST_DIR", Path(tmpdir)):
                payload = {
                    "schema_version": "heretic-v2",
                    "model": "Qwen/Qwen3-4B-Instruct-2507",
                    "quantization": "bnb_4bit",
                    "modifier": "ARA",
                    "scorers": ["BERTClassifier", "KLDivergence"],
                }
                self.assertEqual(self.client.post("/api/manifest", json=payload, headers=AUTH_HEADERS).status_code, 200)
                self.assertEqual(self.client.get("/api/manifest", headers=AUTH_HEADERS).status_code, 200)

    def test_update_checker_offline_fallback_and_cache(self) -> None:
        import httpx

        checker = UpdateChecker(ttl_seconds=300)
        with patch.object(httpx.Client, "get", side_effect=httpx.ConnectError("offline")):
            first = checker.check(force=True)
            self.assertEqual(first.app.status, "offline")
            self.assertTrue(checker.check(force=False).cached)


class TestHFModelBrowser(unittest.TestCase):
    """Verify HF model browser parsing, VRAM fit heuristics, caching, offline fallback, and auth."""

    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_param_size_and_vram_fit_heuristics(self) -> None:
        from backend.hf_models import compute_vram_estimates, compute_vram_fit, estimate_model_params_b

        self.assertEqual(estimate_model_params_b("Qwen/Qwen3-4B-Instruct-2507"), 4.0)
        self.assertEqual(estimate_model_params_b("meta-llama/Llama-3.1-8B-Instruct"), 8.0)
        self.assertIsNotNone(estimate_model_params_b("mistralai/Mixtral-8x7B-Instruct-v0.1"))
        self.assertIsNone(estimate_model_params_b("custom/no-size-hint"))

        fp16, q4 = compute_vram_estimates(4.0)
        self.assertEqual(compute_vram_fit(fp16, q4, available_vram_gb=24.0), "comfortable")
        self.assertEqual(compute_vram_fit(fp16, q4, available_vram_gb=8.0), "4bit_recommended")
        self.assertEqual(compute_vram_fit(fp16, q4, available_vram_gb=2.0), "too_large")
        self.assertEqual(compute_vram_fit(None, None, available_vram_gb=12.0), "unknown")

    def test_hf_proxy_parses_and_caches_results(self) -> None:
        import httpx
        from backend.hf_models import HFModelBrowser

        fake_payload = [
            {
                "id": "Qwen/Qwen2.5-7B-Instruct",
                "author": "Qwen",
                "downloads": 123456,
                "likes": 789,
                "gated": False,
                "pipeline_tag": "text-generation",
                "tags": ["license:apache-2.0", "text-generation"],
            },
            {
                "id": "meta-llama/Llama-3.1-8B-Instruct",
                "author": "meta-llama",
                "downloads": 99999,
                "likes": 555,
                "gated": True,
                "pipeline_tag": "text-generation",
                "cardData": {"license": "llama3.1"},
            },
        ]
        mock_resp = httpx.Response(200, json=fake_payload)
        browser = HFModelBrowser(ttl_seconds=300)
        with patch.object(httpx.Client, "get", return_value=mock_resp):
            first = browser.search(query="qwen", gated_filter="open_only", force=True, vram_override_gb=12.0)
            self.assertEqual(first.status, "ok")
            self.assertEqual(first.source, "huggingface_api")
            self.assertEqual(len(first.models), 1)
            self.assertEqual(first.models[0].license, "apache-2.0")
            self.assertEqual(first.models[0].vram_fit, "4bit_recommended")
            second = browser.search(query="qwen", gated_filter="open_only", force=False, vram_override_gb=12.0)
            self.assertTrue(second.cached)

    def test_hf_proxy_offline_fallback_returns_curated(self) -> None:
        import httpx
        from backend.hf_models import HFModelBrowser

        browser = HFModelBrowser(ttl_seconds=300)
        with patch.object(httpx.Client, "get", side_effect=httpx.ConnectError("offline")):
            res = browser.search(query="Qwen", force=True, vram_override_gb=12.0)
            self.assertEqual(res.status, "offline")
            self.assertEqual(res.source, "curated_fallback")
            self.assertGreaterEqual(len(res.models), 1)

    def test_models_endpoints_require_auth_and_set_headers(self) -> None:
        self.assertEqual(self.client.get("/api/models/curated").status_code, 401)
        self.assertEqual(self.client.get("/api/models/search?q=qwen").status_code, 401)
        ok_resp = self.client.get("/api/models/curated?vram_gb=12", headers=AUTH_HEADERS)
        self.assertEqual(ok_resp.status_code, 200)
        self.assertIn("Content-Security-Policy", ok_resp.headers)
        body = ok_resp.json()
        self.assertEqual(body["source"], "curated")
        self.assertGreaterEqual(len(body["models"]), 6)


class TestCORSPreflightAndSidecar(unittest.TestCase):
    """Verify Tauri/localhost CORS preflight allowlist and sidecar env validation."""

    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_cors_preflight_allows_tauri_and_localhost_origins(self) -> None:
        allowed_origins = [
            "http://tauri.localhost",
            "tauri://localhost",
            "http://127.0.0.1:1420",
            "http://localhost:1420",
        ]
        for origin in allowed_origins:
            with self.subTest(origin=origin):
                resp = self.client.options(
                    "/api/health",
                    headers={
                        "Origin": origin,
                        "Access-Control-Request-Method": "GET",
                        "Access-Control-Request-Headers": "Authorization, Content-Type",
                    },
                )
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.headers.get("access-control-allow-origin"), origin)
                self.assertNotEqual(resp.headers.get("access-control-allow-credentials"), "true")

    def test_cors_preflight_rejects_untrusted_origin(self) -> None:
        resp = self.client.options(
            "/api/health",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Authorization, Content-Type",
            },
        )
        self.assertIsNone(resp.headers.get("access-control-allow-origin"))
        self.assertIn(resp.status_code, (400, 403))

    def test_sidecar_env_validation(self) -> None:
        from backend.tauri_sidecar import parse_port, validate_token

        self.assertEqual(parse_port("8765"), 8765)
        for bad_port in (None, "", "abc", "0", "70000"):
            with self.assertRaises(ValueError):
                parse_port(bad_port)
        self.assertEqual(validate_token("a" * 32), "a" * 32)
        for bad_token in (None, "", "short", "has space " * 3):
            with self.assertRaises(ValueError):
                validate_token(bad_token)

    def test_host_header_ipv6_bracket_parsing(self) -> None:
        self.assertEqual(
            self.client.get("/api/health", headers={"Host": "[127.0.0.1]:8000"}).status_code,
            200,
        )
        self.assertEqual(
            self.client.get("/api/health", headers={"Host": "[::1]:8000"}).status_code,
            400,
        )
        self.assertEqual(
            self.client.get("/api/health", headers={"Host": "[evil.example]:8000"}).status_code,
            400,
        )
        self.assertEqual(
            self.client.get("/api/health", headers={"Host": "[unclosed"}).status_code,
            400,
        )


if __name__ == "__main__":
    unittest.main()
