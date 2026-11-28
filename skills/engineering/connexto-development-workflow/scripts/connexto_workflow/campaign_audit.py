"""Append-only campaign audit trail."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from connexto_workflow.errors import PolicyError
from connexto_workflow.state import atomic_write


def audit_path(repo: Path, campaign_id: str) -> Path:
    if not campaign_id or "/" in campaign_id or ".." in campaign_id:
        raise PolicyError("campaign id is invalid")
    return repo / ".connexto" / "campaigns" / campaign_id / "evidence" / "campaign-audit.jsonl"


def append_campaign_audit(
    repo: Path,
    campaign_id: str,
    *,
    action: str,
    actor_id: str,
    sprint: str,
    details: dict[str, object],
) -> None:
    path = audit_path(repo, campaign_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "actor_id": actor_id,
        "sprint": sprint,
        "details": details,
    }
    line = json.dumps(entry, ensure_ascii=False)
    if path.exists():
        existing = path.read_text(encoding="utf-8")
        if existing and not existing.endswith("\n"):
            existing += "\n"
        atomic_write(path, existing + line + "\n")
    else:
        atomic_write(path, line + "\n")