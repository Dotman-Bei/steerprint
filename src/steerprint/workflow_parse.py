"""Agent detection and census flags from one workflow YAML (spec 3.2). Pure: no I/O."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import yaml

from steerprint.config import HUMAN_TRIGGER_EVENTS

PRODUCT_ORDER = ("claude_code", "codex", "gemini_cli", "opencode")
USES_PATTERNS = {
    "claude_code": re.compile(r"claude-code-(base-)?action", re.IGNORECASE),
    "codex": re.compile(r"codex-action", re.IGNORECASE),
    "gemini_cli": re.compile(r"run-gemini-cli", re.IGNORECASE),
    "opencode": re.compile(r"opencode", re.IGNORECASE),
}
RUN_PATTERNS = {
    "claude_code": re.compile(r"@anthropic-ai/claude-code|\bclaude\s+(-p|--print)\b", re.IGNORECASE),
    "codex": re.compile(r"@openai/codex|\bcodex\s+exec\b", re.IGNORECASE),
    "gemini_cli": re.compile(r"@google/gemini-cli|\bgemini\s+(-p|--prompt)\b", re.IGNORECASE),
    "opencode": re.compile(r"opencode-ai|\bopencode\s+run\b", re.IGNORECASE),
}
HOSTED_RUNNER = re.compile(r"ubuntu-|windows-|macos-", re.IGNORECASE)
SECRET_REF = re.compile(r"secrets\.([A-Za-z_][A-Za-z0-9_]*)")


@dataclass(frozen=True)
class WorkflowInfo:
    product: str | None
    triggers: tuple[str, ...]
    has_cron: bool
    hosted_runner: bool
    explicit_write: bool
    perms_unspecified: bool
    uses_secrets: bool
    outsider_triggerable: bool

    def as_store_dict(self) -> dict[str, Any]:
        return {
            "product": self.product,
            "triggers": list(self.triggers),
            "has_cron": self.has_cron,
            "hosted_runner": self.hosted_runner,
            "explicit_write": self.explicit_write,
            "perms_unspecified": self.perms_unspecified,
            "uses_secrets": self.uses_secrets,
            "outsider_triggerable": self.outsider_triggerable,
        }


def _triggers(on: Any) -> tuple[str, ...]:
    if isinstance(on, str):
        return (on,)
    if isinstance(on, list):
        return tuple(str(x) for x in on)
    if isinstance(on, dict):
        return tuple(str(k) for k in on)
    return ()


def _jobs(doc: dict[Any, Any]) -> list[dict[str, Any]]:
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict):
        return []
    return [job for job in jobs.values() if isinstance(job, dict)]


def _steps(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for job in jobs:
        steps = job.get("steps")
        if isinstance(steps, list):
            out.extend(step for step in steps if isinstance(step, dict))
    return out


def _detect_product(steps: list[dict[str, Any]]) -> str | None:
    found: set[str] = set()
    for step in steps:
        uses, run = step.get("uses"), step.get("run")
        for name in PRODUCT_ORDER:
            if isinstance(uses, str) and USES_PATTERNS[name].search(uses):
                found.add(name)
            if isinstance(run, str) and RUN_PATTERNS[name].search(run):
                found.add(name)
    return next((name for name in PRODUCT_ORDER if name in found), None)


def _if_strings(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "if" and isinstance(value, str):
                yield value
            yield from _if_strings(value)
    elif isinstance(node, list):
        for item in node:
            yield from _if_strings(item)


def _has_write(perms: Any) -> bool:
    if isinstance(perms, str):
        return perms.strip() == "write-all"
    if isinstance(perms, dict):
        return any(isinstance(v, str) and v.strip() == "write" for v in perms.values())
    return False


def _runs_on_hosted(runs_on: Any) -> bool:
    if isinstance(runs_on, str):
        return bool(HOSTED_RUNNER.search(runs_on))
    if isinstance(runs_on, list):
        return any(isinstance(x, str) and HOSTED_RUNNER.search(x) for x in runs_on)
    return False


def parse_workflow(text: str) -> WorkflowInfo | None:
    """Parse one workflow file. None when the YAML is invalid or not a mapping."""
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError:
        return None
    if not isinstance(doc, dict):
        return None
    triggers = _triggers(doc.get("on", doc.get(True)))
    jobs = _jobs(doc)
    job_perms = [job["permissions"] for job in jobs if "permissions" in job]
    explicit_write = _has_write(doc.get("permissions")) or any(_has_write(p) for p in job_perms)
    perms_unspecified = "permissions" not in doc and not job_perms
    secret_names = {m.group(1) for m in SECRET_REF.finditer(text)} - {"GITHUB_TOKEN"}
    gated = any("author_association" in s for s in _if_strings(doc))
    outsider = bool(set(triggers) & set(HUMAN_TRIGGER_EVENTS)) and not gated
    return WorkflowInfo(
        product=_detect_product(_steps(jobs)),
        triggers=triggers,
        has_cron="schedule" in triggers,
        hosted_runner=any(_runs_on_hosted(job.get("runs-on")) for job in jobs),
        explicit_write=explicit_write,
        perms_unspecified=perms_unspecified,
        uses_secrets=bool(secret_names),
        outsider_triggerable=outsider,
    )
