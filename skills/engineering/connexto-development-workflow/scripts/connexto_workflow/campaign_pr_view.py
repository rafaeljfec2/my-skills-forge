"""Shared GitHub pull-request view helpers."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from connexto_workflow.errors import PolicyError, WorkflowError
from connexto_workflow.redact import redact

_SHA = re.compile(r"^[0-9a-f]{40}$")
_ALLOWED_CHECKS = {"SUCCESS", "NEUTRAL", "SKIPPED"}
CI_CLASSIFICATIONS = frozenset({"success", "failure", "pending", "missing", "not_applicable"})


def require_sha(value: str, label: str) -> None:
    if _SHA.fullmatch(value) is None:
        raise PolicyError(f"{label} sha must be 40 lowercase hex characters")


def view_pull_request(repo: Path, gh_bin: str, number: int) -> dict[str, object]:
    viewed = subprocess.run(
        [
            gh_bin,
            "pr",
            "view",
            str(number),
            "--json",
            "state,mergeCommit,headRefOid,headRefName,baseRefName,statusCheckRollup,url",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    if viewed.returncode != 0:
        raise WorkflowError(redact(viewed.stderr.strip()) or "gh pr view failed")
    payload = json.loads(viewed.stdout)
    if not isinstance(payload, dict):
        raise PolicyError("pull request view is missing")
    return payload


def rollup_is_green(payload: dict[str, object]) -> bool:
    rollup = payload.get("statusCheckRollup")
    if not isinstance(rollup, list) or not rollup:
        return False
    for item in rollup:
        if not isinstance(item, dict):
            return False
        conclusion = item.get("conclusion") or item.get("state")
        if conclusion not in _ALLOWED_CHECKS:
            return False
    return True


def require_green_rollup(payload: dict[str, object]) -> None:
    if not rollup_is_green(payload):
        rollup = payload.get("statusCheckRollup")
        if not isinstance(rollup, list) or not rollup:
            raise PolicyError("pull request checks are missing")
        raise PolicyError("pull request checks are not green")