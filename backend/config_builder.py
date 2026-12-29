"""Heretic v2.x TOML config generator, v1.x detector, and safe CLI argv builder."""

from __future__ import annotations

import re
import shlex
import shutil

from .schemas import ConfigValidationResponse, HereticConfigRequest, V1_INCOMPATIBLE_KEYS

MODIFIER_PLUGINS: dict[str, str] = {
    "ARA": "heretic.modifiers.ara.ARA",
    "Abliteration": "heretic.modifiers.abliteration.Abliteration",
}

SCORER_PLUGINS: dict[str, tuple[str, str]] = {
    "BERTClassifier": ("heretic.scorers.bert_classifier.BERTClassifier", "minimize"),
    "KeywordRate": ("heretic.scorers.keyword_rate.KeywordRate", "minimize"),
    "KLDivergence": ("heretic.scorers.kl_divergence.KLDivergence", "minimize"),
    "ResponseLength": ("heretic.scorers.response_length.ResponseLength", "minimize"),
    "BenchmarkScore": ("heretic.scorers.benchmark_score.BenchmarkScore", "maximize"),
}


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
    """Serialize a validated HereticConfigRequest into Heretic v2.1+ TOML format."""
    lines = [
        f"# Heretic Studio (v2.x schema) - preset base: config.{config.preset}.toml",
        "# Note: Heretic 1.x config files are NOT compatible with Heretic 2.x.",
        "",
        f'model = "{_escape_toml_string(config.model)}"',
        f'quantization = "{config.quantization}"',
        f"batch_size = {config.batch_size}",
        f"n_trials = {config.n_trials}",
    ]
    if config.n_startup_trials is not None:
        lines.append(f"n_startup_trials = {config.n_startup_trials}")
    if config.max_response_length is not None:
        lines.append(f"max_response_length = {config.max_response_length}")
    if config.study_checkpoint_dir:
        lines.append(f'study_checkpoint_dir = "{_escape_toml_string(config.study_checkpoint_dir)}"')
    if config.checkpoint_action:
        lines.append(f'checkpoint_action = "{config.checkpoint_action}"')
    if config.trial_index is not None:
        lines.append(f"trial_index = {config.trial_index}")
    if config.model_action:
        lines.append(f'model_action = "{config.model_action}"')
    if config.save_directory:
        lines.append(f'save_directory = "{_escape_toml_string(config.save_directory)}"')
    if config.export_strategy:
        lines.append(f'export_strategy = "{config.export_strategy}"')
    if config.system_prompt.strip():
        lines.append(f'system_prompt = "{_escape_toml_string(config.system_prompt.strip())}"')

    modifier_plugin = MODIFIER_PLUGINS[config.modifier]
    lines.extend(
        [
            "",
            "# Plugin selection (Heretic v2.x array-of-tables schema)",
            "[[modifiers]]",
            f'plugin = "{modifier_plugin}"',
        ]
    )

    for scorer in config.scorers:
        scorer_plugin, optimization = SCORER_PLUGINS[scorer]
        lines.extend(
            [
                "",
                "[[scorers]]",
                f'plugin = "{scorer_plugin}"',
                f'optimization = "{optimization}"',
            ]
        )

    lines.extend(["", f"[modifier.{config.modifier}]"])
    if config.modifier == "ARA":
        lora_rank = max(4, min(128, round(50 * config.kernel_strength)))
        lines.append(f"lora_rank = {lora_rank}")
        lines.append(f"preserve_row_magnitudes = {'true' if config.norm_preservation else 'false'}")
    else:
        row_norm = "pre" if config.norm_preservation else "none"
        lines.append(f'row_normalization = "{row_norm}"')

    return "\n".join(lines) + "\n"


def build_argv(config: HereticConfigRequest, config_path: str = "config.toml") -> list[str]:
    """Build a strict argv list for running Heretic v2.x without shell=True."""
    executable = shutil.which("heretic") or "heretic"
    argv = [
        executable,
        "--model",
        config.model,
        "--n-trials",
        str(config.n_trials),
    ]
    if config.quantization != "none":
        argv.extend(["--quantization", config.quantization])
    if config.batch_size > 0:
        argv.extend(["--batch-size", str(config.batch_size)])
    if config.n_startup_trials is not None:
        argv.extend(["--n-startup-trials", str(config.n_startup_trials)])
    if config.max_response_length is not None:
        argv.extend(["--max-response-length", str(config.max_response_length)])
    if config.study_checkpoint_dir:
        argv.extend(["--study-checkpoint-dir", config.study_checkpoint_dir])
    if config.checkpoint_action:
        argv.extend(["--checkpoint-action", config.checkpoint_action])
    if config.trial_index is not None:
        argv.extend(["--trial-index", str(config.trial_index)])
    if config.model_action:
        argv.extend(["--model-action", config.model_action])
    if config.save_directory:
        argv.extend(["--save-directory", config.save_directory])
    if config.export_strategy:
        argv.extend(["--export-strategy", config.export_strategy])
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
