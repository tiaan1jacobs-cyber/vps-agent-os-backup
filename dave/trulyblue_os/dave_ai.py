"""Shared, auditable AI runtime for Dave's substantive marketing workers.

Python remains responsible for state, eligibility, approval and publishing gates.
This module is the controlled model boundary: every required AI worker either
returns structured output with provenance or blocks the pipeline clearly.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class AIWorkerBlocked(RuntimeError):
    """Raised when a required AI worker cannot complete safely."""

    def __init__(self, worker: str, reason: str, *, metadata: dict[str, Any] | None = None):
        self.worker = worker
        self.reason = reason
        self.metadata = metadata or {}
        super().__init__(f"AI worker {worker} blocked: {reason}")


DEFAULT_PROMPTS: dict[str, str] = {
    "research": """You are Dave's research analyst for TrulyBlue. Synthesize only the supplied evidence. Identify audience problems, content opportunities, useful formats, and confidence. Do not invent current facts. Return JSON with: summary, audience_problems, opportunities, format_recommendations, evidence_gaps, confidence.""",
    "strategy": """You are Dave's marketing strategist. Turn the supplied research, product context and recent learning into a practical content strategy. Prefer specific audience situations over generic product promotion. Return JSON with: objective, audience, priority_angles, content_mix, posting_guidance, risks, reasoning.""",
    "asset_analysis": """You are Dave's asset intelligence analyst. Analyse the supplied structured media metadata and identify each asset's likely role, audience, product/category clues, format strengths, risks and gaps. Do not claim that a product is currently sold; that is a deterministic catalogue decision. Return JSON with: assets, gaps, recommendations, confidence.""",
    "writer": """You are Dave's TrulyBlue Instagram copywriter. Write for the exact asset and strategy supplied. Make every asset's hook, caption and CTA genuinely different. Use concrete scenes and useful product-specific context. Allowed benefits include reducing eye strain, improving sleep, increasing productivity, enhanced visual comfort and preventative eye care. Do not use medical guarantees, clinical claims, invented prices, competitor names or internal filenames. Return JSON with: hook, caption, cta, hashtags, alt_text, cover_text.""",
    "review": """You are Dave's independent final content reviewer. Check the supplied draft against the exact asset metadata, product eligibility result, TrulyBlue rules and platform requirements. Be strict. Return JSON with: passed, reasons, required_changes, claim_flags, product_status_ok, asset_match_ok, brand_quality_ok, platform_ok, confidence.""",
    "learning": """You are Dave's learning analyst. Analyse supplied approval feedback, execution results and performance. Identify supported patterns, rejected patterns, evidence strength and next-run guidance. Do not silently rewrite prompts or rules. Return JSON with: patterns, rejected_patterns, lessons, prompt_change_proposals, confidence.""",
    "prompt_improver": """You are Dave's prompt improvement analyst. Propose worker-scoped prompt changes from the supplied evidence. Never propose silent activation. Return JSON with: proposals, evidence, risks, evaluation_plan.""",
}

DEFAULT_RULES = {
    "version": "rules-v1",
    "brand": "TrulyBlue / Truly Group",
    "allowed_benefits": [
        "reduce eye strain",
        "improve sleep",
        "increase productivity",
        "enhanced visual comfort",
        "preventative eye care / protecting vision",
    ],
    "banned_claims": [
        "scientifically proven",
        "clinically proven",
        "clinically tested",
        "doctor recommended",
        "FDA approved",
        "cures",
        "treats",
        "guaranteed",
    ],
    "hard_gates": [
        "unknown product status blocks promotion",
        "only approved records may publish",
        "exact reviewed media and caption version are required",
        "verified Instagram account is required",
    ],
}

DEFAULT_MODELS = {
    "enabled": False,
    "default_timeout_seconds": 120,
    "default_retries": 0,
    "workers": {
        "research": {"model": "qwen2.5:3b-instruct", "base_url": "http://127.0.0.1:11434/v1/chat/completions", "provider": "ollama-openai-compatible", "required": True},
        "strategy": {"model": "qwen2.5:3b-instruct", "base_url": "http://127.0.0.1:11434/v1/chat/completions", "provider": "ollama-openai-compatible", "required": True},
        "asset_analysis": {"model": "qwen2.5:3b-instruct", "base_url": "http://127.0.0.1:11434/v1/chat/completions", "provider": "ollama-openai-compatible", "required": True, "capability": "structured-metadata-text"},
        "writer": {"model": "qwen2.5:3b-instruct", "base_url": "http://127.0.0.1:11434/v1/chat/completions", "provider": "ollama-openai-compatible", "required": True},
        "review": {"model": "qwen2.5:3b-instruct", "base_url": "http://127.0.0.1:11434/v1/chat/completions", "provider": "ollama-openai-compatible", "required": True},
        "learning": {"model": "qwen2.5:3b-instruct", "base_url": "http://127.0.0.1:11434/v1/chat/completions", "provider": "ollama-openai-compatible", "required": True},
        "prompt_improver": {"model": "qwen2.5:3b-instruct", "base_url": "http://127.0.0.1:11434/v1/chat/completions", "provider": "ollama-openai-compatible", "required": True},
    },
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]


def _read_json(path: Path, fallback: dict[str, Any]) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else fallback
    except (FileNotFoundError, json.JSONDecodeError):
        return fallback


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True), encoding="utf-8")


def ensure_ai_files(repo_root: Path | str) -> None:
    root = Path(repo_root)
    config = root / "data" / "dave_ai_config.json"
    registry = root / "data" / "dave_prompt_registry.json"
    rules = root / "data" / "dave_rules.json"
    if not config.exists():
        _write_json(config, DEFAULT_MODELS)
    if not rules.exists():
        _write_json(rules, DEFAULT_RULES)
    if not registry.exists():
        _write_json(
            registry,
            {
                "schema_version": 1,
                "workers": {
                    worker: {
                        "active_version": "v1",
                        "versions": [{"version": "v1", "status": "active", "created_at": _now(), "author": "Dave", "text": text}]
                    }
                    for worker, text in DEFAULT_PROMPTS.items()
                },
            },
        )


class AIModelRunner:
    def __init__(self, repo_root: Path | str, *, config_path: Path | str | None = None):
        self.repo_root = Path(repo_root)
        ensure_ai_files(self.repo_root)
        self.config_path = Path(config_path) if config_path else self.repo_root / "data" / "dave_ai_config.json"
        self.config = _read_json(self.config_path, DEFAULT_MODELS)
        self.enabled = bool(self.config.get("enabled", False))
        self.rules = _read_json(self.repo_root / "data" / "dave_rules.json", DEFAULT_RULES)
        self.registry_path = self.repo_root / "data" / "dave_prompt_registry.json"
        self.registry = _read_json(self.registry_path, {"workers": {}})
        self.ledger_path = self.repo_root / "reports" / "ai_runs" / "latest" / "ai_run_ledger.jsonl"

    def profile(self, worker: str) -> dict[str, Any]:
        profile = dict(self.config.get("workers", {}).get(worker, {}))
        if not profile:
            profile = dict(self.config.get("default", {}))
        return profile

    def prompt(self, worker: str) -> tuple[str, str]:
        item = self.registry.get("workers", {}).get(worker, {})
        version = item.get("active_version", "v1")
        for entry in item.get("versions", []):
            if entry.get("version") == version:
                return str(entry.get("text", "")), str(version)
        return DEFAULT_PROMPTS.get(worker, "You are a Dave marketing worker. Return strict JSON."), str(version)

    def run_json(self, worker: str, input_data: dict[str, Any], *, output_schema: str = "JSON object") -> dict[str, Any]:
        started = time.monotonic()
        profile = self.profile(worker)
        prompt, prompt_version = self.prompt(worker)
        metadata = {
            "worker": worker,
            "model": profile.get("model", "unknown"),
            "provider": profile.get("provider", "unknown"),
            "prompt_version": prompt_version,
            "rules_version": self.rules.get("version", "unknown"),
            "input_digest": _digest(input_data),
            "started_at": _now(),
        }
        if not self.config.get("enabled", True):
            return self._blocked(worker, "AI runtime is disabled in dave_ai_config.json", metadata, started)
        base_url = str(profile.get("base_url") or os.getenv("DAVE_AI_BASE_URL", "")).strip()
        model = str(profile.get("model") or os.getenv("DAVE_AI_MODEL", "")).strip()
        if not base_url or not model:
            return self._blocked(worker, "No model route is configured", metadata, started)
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": (
                    "You are a controlled Dave marketing worker. Return exactly one complete JSON object. "
                    "Use concise values and short lists (maximum 5 items). Never include markdown fences, commentary, or an unfinished string. "
                    + prompt + "\n\nBusiness rules:\n" + json.dumps(self.rules, sort_keys=True) + f"\n\nOutput contract: {output_schema}"
                )},
                {"role": "user", "content": json.dumps(input_data, ensure_ascii=False, sort_keys=True)},
            ],
            "temperature": float(profile.get("temperature", 0.2)),
            "max_tokens": int(profile.get("max_tokens", 600)),
            "response_format": {"type": "json_object"},
        }
        headers = {"Content-Type": "application/json"}
        api_key_env = str(profile.get("api_key_env", "")).strip()
        if api_key_env and os.getenv(api_key_env):
            headers["Authorization"] = f"Bearer {os.environ[api_key_env]}"
        retries = int(profile.get("retries", self.config.get("default_retries", 1)))
        last_error = ""
        for attempt in range(retries + 1):
            try:
                request = urllib.request.Request(base_url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
                with urllib.request.urlopen(request, timeout=int(profile.get("timeout_seconds", self.config.get("default_timeout_seconds", 180)))) as response:
                    raw = response.read().decode("utf-8")
                envelope = json.loads(raw)
                content = envelope.get("choices", [{}])[0].get("message", {}).get("content", "")
                result = _parse_json_content(content)
                if not isinstance(result, dict):
                    raise ValueError("model output must be a JSON object")
                metadata.update({"status": "complete", "attempts": attempt + 1, "latency_ms": int((time.monotonic() - started) * 1000), "output_digest": _digest(result), "completed_at": _now()})
                self._record(metadata)
                return {**result, "ai_metadata": metadata}
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError, ValueError, KeyError) as exc:
                last_error = str(exc)
        return self._blocked(worker, last_error or "Unknown model error", metadata, started)

    def _blocked(self, worker: str, reason: str, metadata: dict[str, Any], started: float) -> dict[str, Any]:
        metadata.update({"status": "blocked", "reason": reason, "latency_ms": int((time.monotonic() - started) * 1000), "completed_at": _now()})
        self._record(metadata)
        profile = self.profile(worker)
        if profile.get("required", True):
            raise AIWorkerBlocked(worker, reason, metadata=metadata)
        return {"ai_metadata": metadata, "status": "skipped", "reason": reason}

    def _record(self, metadata: dict[str, Any]) -> None:
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        with self.ledger_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(metadata, sort_keys=True) + "\n")


def _parse_json_content(content: str) -> Any:
    text = str(content or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        if text.endswith("```"):
            text = text[:-3]
    return json.loads(text.strip())


def control_room_payload(repo_root: Path | str) -> dict[str, Any]:
    runner = AIModelRunner(repo_root)
    workers = []
    for worker, item in runner.registry.get("workers", {}).items():
        profile = runner.profile(worker)
        active = item.get("active_version", "v1")
        versions = item.get("versions", [])
        workers.append({
            "key": worker,
            "active_version": active,
            "versions": versions,
            "model": profile.get("model", "unknown"),
            "provider": profile.get("provider", "unknown"),
            "required": bool(profile.get("required", True)),
            "dependencies": ["brand rules", "product eligibility", "learning snapshot"],
        })
    return {"config": runner.config, "rules": runner.rules, "workers": workers}


def save_prompt_draft(repo_root: Path | str, worker: str, text: str, *, author: str = "You") -> dict[str, Any]:
    root = Path(repo_root)
    ensure_ai_files(root)
    path = root / "data" / "dave_prompt_registry.json"
    registry = _read_json(path, {"schema_version": 1, "workers": {}})
    item = registry.setdefault("workers", {}).setdefault(worker, {"active_version": "v1", "versions": []})
    versions = item.setdefault("versions", [])
    next_number = max([int(str(v.get("version", "v0")).lstrip("v").split(".")[0]) for v in versions if str(v.get("version", "")).lstrip("v").split(".")[0].isdigit()] or [0]) + 1
    version = f"v{next_number}"
    entry = {"version": version, "status": "draft", "created_at": _now(), "author": author, "text": text}
    versions.append(entry)
    _write_json(path, registry)
    return entry


def activate_prompt(repo_root: Path | str, worker: str, version: str) -> dict[str, Any]:
    root = Path(repo_root)
    path = root / "data" / "dave_prompt_registry.json"
    registry = _read_json(path, {"schema_version": 1, "workers": {}})
    item = registry.get("workers", {}).get(worker)
    if not item:
        raise ValueError(f"unknown prompt worker: {worker}")
    selected = next((v for v in item.get("versions", []) if v.get("version") == version), None)
    if not selected:
        raise ValueError(f"unknown prompt version: {version}")
    item["active_version"] = version
    for entry in item.get("versions", []):
        entry["status"] = "active" if entry.get("version") == version else ("superseded" if entry.get("status") == "active" else entry.get("status", "draft"))
    _write_json(path, registry)
    return selected
