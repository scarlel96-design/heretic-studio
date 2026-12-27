"""Heretic v2.x TOML config generator, v1.x detector, and safe CLI argv builder."""

from __future__ import annotations

import re
import shlex
import shutil

from .schemas import ConfigValidationResponse, HereticConfigRequest, V1_INCOMPATIBLE_KEYS


def _escape_toml_string(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def detect_v1_keys(raw_toml: str) -> list[str]:
    """Scan raw TOML text for known Heretic 1.x keys incompatible with v2.x."""
    if not raw_toml:
        return []
    found: list[str] = []
    key_pattern = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", re.MULTILINE)
    for match in key_pattern.finditer(raw_toml):
        key = match.group(1)
        if key in V1_INCOMPATIBLE_KEYS and key not in found:
            found.append(key)
    return found


def build_toml(config: HereticConfigRequest) -> str:
    """Serialize a validated HereticConfigRequest into Heretic v2.x TOML format."""
    scorers_serialized = ", ".join(f'"{_escape_toml_string(s)}"' for s in config.scorers)
    lines = [
        f"# Heretic Studio (v2.x schema) - preset base: config.{config.preset}.toml",
        "# Note: Heretic 1.x config files are NOT compatible with Heretic 2.x.",
        "",
        f'model = "{_escape_toml_string(config.model)}"',
        f'quantization = "{config.quantization}"',
        f"batch_size = {config.batch_size}",
        f"n_trials = {config.n_trials}",
        "",
        "# Plugin selection (v2.x supports a single modifier per run)",
        f'modifiers = ["{config.modifier}"]',
        f"scorers = [{scorers_serialized}]",
    ]
    if config.system_prompt.strip():
        lines.append(f'system_prompt = "{_escape_toml_string(config.system_prompt.strip())}"')

    lines.extend(["", f"[modifier.{config.modifier}]"])
    if config.modifier == "ARA":
        lines.append(f"rank_scale = {config.kernel_strength:.2f}")
    else:
        lines.append(f"ablation_weight_scale = {config.kernel_strength:.2f}")
        lines.append(f"norm_preservation = {'true' if config.norm_preservation else 'false'}")

    for scorer in config.scorers:
        lines.extend(["", f"[scorer.{scorer}]", "enabled = true"])

    return "\n".join(lines) + "\n"


def build_argv(config: HereticConfigRequest, config_path: str = "config.toml") -> list[str]:
    """Build a strict argv list for running Heretic without shell=True."""
    executable = shutil.which("heretic") or "heretic"
    argv = [
        executable,
        config.model,
        "--n-trials",
        str(config.n_trials),
    ]
    if config.quantization != "none":
        argv.extend(["--quantization", config.quantization])
    if config.batch_size > 0:
        argv.extend(["--batch-size", str(config.batch_size)])
    # config_path is passed via HERETIC_CONFIG_FILE env var by the runner
    return argv


def build_cli_preview(config: HereticConfigRequest, config_path: str = "config.toml") -> str:
    argv = build_argv(config, config_path=config_path)
    quoted_args = " ".join(shlex.quote(part) for part in argv)
    return f"HERETIC_CONFIG_FILE={shlex.quote(config_path)} {quoted_args}"


def validate_configuration(
    config: HereticConfigRequest,
    raw_toml: str = "",
) -> ConfigValidationResponse:
    """Validate config strictly and flag Heretic v1.x incompatibilities."""
    warnings: list[str] = []
    v1_keys = detect_v1_keys(raw_toml)

    if v1_keys:
        warnings.append(
            f"Detected Heretic 1.x incompatible key(s): {', '.join(v1_keys)}. "
            "Migrate to the v2.x plugin schema (modifiers / scorers)."
        )
    if config.quantization == "none" and config.batch_size > 32:
        warnings.append(
            "High batch_size without bnb_4bit quantization may exceed VRAM on consumer GPUs."
        )
    if config.n_trials < 20:
        warnings.append(
            "Low n_trials (< 20) may under-explore the Optuna TPE Pareto frontier."
        )

    toml_text = build_toml(config)
    argv = build_argv(config)
    cli_preview = build_cli_preview(config)

    return ConfigValidationResponse(
        valid=len(v1_keys) == 0,
        warnings=warnings,
        errors=[],
        v1_keys_detected=v1_keys,
        toml=toml_text,
        argv=argv,
        cli_preview=cli_preview,
    )
