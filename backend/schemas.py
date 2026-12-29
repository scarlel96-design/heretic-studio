"""Pydantic v2 schemas matching Heretic v2.x configuration and Studio API contracts."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_MODIFIERS = ("ARA", "Abliteration")
ALLOWED_SCORERS = (
    "BERTClassifier",
    "KeywordRate",
    "KLDivergence",
    "ResponseLength",
    "BenchmarkScore",
)
ALLOWED_PRESETS = (
    "default",
    "noslop",
    "nohumor",
    "nosyco",
    "emotions",
    "terse",
    "classifier",
    "piqa",
)

# Known Heretic v1.x keys that are incompatible with v2.x plugin schema
V1_INCOMPATIBLE_KEYS = frozenset(
    {
        "good_prompts",
        "bad_prompts",
        "abliteration_method",
        "direction_index",
        "max_weight",
        "min_weight",
        "refusal_markers",
    }
)


class HereticConfigRequest(BaseModel):
    """Strict Heretic v2.x configuration request model."""

    model_config = ConfigDict(extra="forbid")

    model: str = Field(..., min_length=1, max_length=256)
    preset: Literal[
        "default",
        "noslop",
        "nohumor",
        "nosyco",
        "emotions",
        "terse",
        "classifier",
        "piqa",
    ] = "default"
    quantization: Literal["none", "bnb_4bit"] = "none"
    batch_size: int = Field(default=0, ge=0, le=512)
    n_trials: int = Field(default=100, ge=1, le=2000)
    modifier: Literal["ARA", "Abliteration"] = "ARA"
    scorers: list[
        Literal[
            "BERTClassifier",
            "KeywordRate",
            "KLDivergence",
            "ResponseLength",
            "BenchmarkScore",
        ]
    ] = Field(default_factory=lambda: ["BERTClassifier", "KLDivergence"], min_length=1)
    kernel_strength: float = Field(default=0.85, ge=0.1, le=2.0)
    norm_preservation: bool = True
    system_prompt: str = Field(default="", max_length=8000)
    n_startup_trials: int | None = Field(default=None, ge=0, le=2000)
    max_response_length: int | None = Field(default=None, ge=1, le=4096)
    study_checkpoint_dir: str | None = Field(default=None, max_length=512)
    checkpoint_action: Literal["continue", "restart"] | None = None
    trial_index: int | None = Field(default=None, ge=0, le=2000)
    model_action: Literal["save", "upload"] | None = None
    save_directory: str | None = Field(default=None, max_length=512)
    export_strategy: Literal["merge", "adapter"] | None = None

    @field_validator("model")
    @classmethod
    def validate_model_path(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Model ID or local path cannot be empty.")
        if any(ch in cleaned for ch in ("\n", "\r", "\x00", ";", "&", "|", "`")):
            raise ValueError("Model identifier contains disallowed control characters.")
        if "/" not in cleaned and "\\" not in cleaned and not cleaned.startswith("."):
            raise ValueError(
                "Use a Hugging Face model ID (e.g., org/model) or relative/local path."
            )
        return cleaned

    @field_validator("save_directory", "study_checkpoint_dir")
    @classmethod
    def validate_optional_dir_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if any(ch in cleaned for ch in ("\n", "\r", "\x00", ";", "&", "|", "`")):
            raise ValueError("Directory path contains disallowed control characters.")
        return cleaned

    @field_validator("scorers")
    @classmethod
    def deduplicate_scorers(cls, value: list[str]) -> list[str]:
        seen: list[str] = []
        for item in value:
            if item not in seen:
                seen.append(item)
        if not seen:
            raise ValueError("At least one scorer plugin must be enabled.")
        return seen


class ConfigValidationRequest(BaseModel):
    """Flexible payload for validating raw config keys (including v1.x detection)."""

    config: HereticConfigRequest
    raw_toml: str = Field(default="", max_length=100_000)


class ConfigValidationResponse(BaseModel):
    valid: bool
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    v1_keys_detected: list[str] = Field(default_factory=list)
    toml: str = ""
    argv: list[str] = Field(default_factory=list)
    cli_preview: str = ""


class JobStartRequest(BaseModel):
    config: HereticConfigRequest
    dry_run: bool = False


class JobStatusResponse(BaseModel):
    job_id: str
    status: Literal["idle", "running", "completed", "failed", "cancelled"]
    started_at: str | None = None
    finished_at: str | None = None
    exit_code: int | None = None
    argv: list[str] = Field(default_factory=list)
    log_count: int = 0
    error: str | None = None


class EnvironmentResponse(BaseModel):
    app_version: str
    python_version: str
    platform: str
    os_name: str
    torch_available: bool
    torch_version: str | None = None
    accelerator: Literal["cuda", "mps", "cpu", "unavailable"]
    cuda_device_name: str | None = None
    heretic_cli_path: str | None = None
    heretic_cli_available: bool
    blood_tools: dict[str, bool]


class RepoUpdateInfo(BaseModel):
    repository: str
    current_version: str | None = None
    latest_version: str | None = None
    release_url: str | None = None
    update_available: bool = False
    status: Literal["ok", "offline", "rate_limited", "error"]
    message: str


class UpdateCheckResponse(BaseModel):
    checked_at: str
    cached: bool
    app: RepoUpdateInfo
    upstream: RepoUpdateInfo
    manual_steps: list[str]


class ReproduceManifestRequest(BaseModel):
    schema_version: str = Field(default="heretic-v2", max_length=64)
    model: str = Field(..., min_length=1, max_length=256)
    quantization: Literal["none", "bnb_4bit"] = "none"
    modifier: Literal["ARA", "Abliteration"] = "ARA"
    scorers: list[str] = Field(default_factory=list)
    selected_trial: dict | None = None
    note: str = Field(default="", max_length=1000)
