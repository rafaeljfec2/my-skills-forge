"""Regression fixture for supplemental acceptance PR recovery (CAD-031 style)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from datetime import datetime, timezone

from campaign_fixture import _git, _init_remote_repo
from connexto_workflow.campaign_recovery import _changed_files_for_pr
from connexto_workflow.campaign_store import _save
from connexto_workflow.campaign_workflow_paths import collect_workflow_path_filters
from connexto_workflow.campaign import (
    init_campaign,
    load_campaign,
    open_sprint,
    reassociate_acceptance_merged_head,
    reassociate_merged_head,
    reconcile,
    record_ci_disposition,
    record_review,
    register_acceptance_pull_request,
    register_existing_pull_request,
)
from connexto_workflow.campaign_recovery import evidence_ci_disposition_path
from connexto_workflow.errors import PolicyError


class Cad031RecoveryTests(unittest.TestCase):
    def test_legacy_commands_still_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            repo, gh, head62, merge62, head63, merge63 = _cad031_repo(root)
            with self.assertRaises(PolicyError):
                register_existing_pull_request(
                    repo,
                    "phase13",
                    sprint="031",
                    pull_request=63,
                    gh_bin=gh,
                )
            _write_pr_json(root, 62, head62, merge62, rollup=[])
            with self.assertRaises(PolicyError):
                reassociate_merged_head(
                    repo,
                    "phase13",
                    sprint="031",
                    pull_request=62,
                    head_sha=head62,
                    merge_sha=merge62,
                    gh_bin=gh,
                )

    def test_acceptance_recovery_closes_sprint(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            repo, gh, head62, _merge62, head63, merge63 = _cad031_repo(root)
            _write_pr_json(root, 63, head63, merge63, rollup=[])
            register_acceptance_pull_request(
                repo,
                "phase13",
                sprint="031",
                pull_request=63,
                relation="acceptance",
                rationale="Operator accepted ADR-0177 Option A.",
                actor_id="operator",
                gh_bin=gh,
            )
            state = load_campaign(repo, "phase13")
            sprint = state["sprints"][0]
            self.assertEqual(sprint["pr_number"], 62)
            self.assertEqual(len(sprint["acceptance_prs"]), 1)
            self.assertEqual(sprint["acceptance_prs"][0]["pr_number"], 63)
            evidence = _na_evidence(state, sprint, 63, head63, merge63, repo)
            rel = evidence_ci_disposition_path(repo, "phase13", 63).relative_to(repo).as_posix()
            evidence_path = repo / rel
            evidence_path.parent.mkdir(parents=True, exist_ok=True)
            evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
            record_ci_disposition(
                repo,
                "phase13",
                sprint="031",
                pull_request=63,
                classification="not_applicable",
                actor_id="validator",
                approver_id="approver",
                evidence_path=rel,
                gh_bin=gh,
            )
            dispositions = load_campaign(repo, "phase13")["sprints"][0]["ci_dispositions"]
            self.assertEqual(dispositions["63"]["classification"], "not_applicable")
            _git(repo, "checkout", head63)
            record_review(
                repo,
                "phase13",
                stage="pre-pr",
                verdict="APPROVED",
                actor_id="pre-pr",
                session_id="session-pre",
            )
            record_review(
                repo,
                "phase13",
                stage="post-pr",
                verdict="APPROVED",
                actor_id="post-pr",
                session_id="session-post",
            )
            closed = reassociate_acceptance_merged_head(
                repo,
                "phase13",
                sprint="031",
                pull_request=63,
                head_sha=head63,
                merge_sha=merge63,
                gh_bin=gh,
                actor_id="operator",
            )
            self.assertEqual(closed["sprints"][0]["status"], "merged")
            self.assertEqual(closed["sprints"][0]["pr_number"], 62)
            self.assertIsNone(closed["current_sprint"])
            report = reconcile(repo, "phase13", gh_bin=gh)
            self.assertTrue(report["sprints"][0]["merge_on_integration"])
            self.assertEqual(report["sprints"][1]["status"], "pending")

    def test_empty_rollup_without_na_stays_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            repo, gh, _h62, _m62, head63, merge63 = _cad031_repo(root)
            _write_pr_json(root, 63, head63, merge63, rollup=[])
            register_acceptance_pull_request(
                repo,
                "phase13",
                sprint="031",
                pull_request=63,
                relation="acceptance",
                rationale="acceptance",
                actor_id="operator",
                gh_bin=gh,
            )
            _git(repo, "checkout", head63)
            record_review(
                repo,
                "phase13",
                stage="pre-pr",
                verdict="APPROVED",
                actor_id="pre-pr",
                session_id="session-pre",
            )
            record_review(
                repo,
                "phase13",
                stage="post-pr",
                verdict="APPROVED",
                actor_id="post-pr",
                session_id="session-post",
            )
            with self.assertRaises(PolicyError):
                reassociate_acceptance_merged_head(
                    repo,
                    "phase13",
                    sprint="031",
                    pull_request=63,
                    head_sha=head63,
                    merge_sha=merge63,
                    gh_bin=gh,
                )


PHASE13_PLAN = """### Sprint 031 — Host ADR

**Feature:** CAD-031 · **Branch:** feat/cad-031-adr

1. **T1 — spec.** AC: spec
2. **T2 — docs.** AC: docs
3. **T3 — review.** AC: review
4. **T4 — close.** AC: close

### Sprint 032 — Next slice

**Feature:** CAD-032 · **Branch:** feat/cad-032-next

1. **T1 — a.** AC: a
2. **T2 — b.** AC: b
3. **T3 — c.** AC: c
4. **T4 — d.** AC: d
"""


def _cad031_repo(root: Path) -> tuple[Path, str, str, str, str, str]:
    repo, _bare = _init_remote_repo(root)
    workflows = repo / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "compiler-ci.yml").write_text(
        """name: compiler-ci
on:
  pull_request:
    paths:
      - "compiler/**"
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - run: echo ok
""",
        encoding="utf-8",
    )
    init_campaign(
        repo,
        campaign_id="phase13",
        plan_text=PHASE13_PLAN,
        integration_branch="pilot-develop",
        release_branch="main",
        protect_branches=["develop"],
    )
    open_sprint(repo, "phase13", "031")
    docs = repo / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "adr-original.md").write_text("original\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "docs: original adr")
    head62 = _git(repo, "rev-parse", "HEAD")
    _git(repo, "push", "origin", "HEAD:feat/cad-031-adr")
    _git(repo, "checkout", "pilot-develop")
    _git(repo, "merge", "--no-ff", head62, "-m", "Merge PR 62")
    merge62 = _git(repo, "rev-parse", "HEAD")
    _git(repo, "push", "origin", "pilot-develop")
    _git(repo, "checkout", "-b", "feat/cad-031-accept")
    (docs / "adr-accepted.md").write_text("accepted\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "docs: accept adr")
    head63 = _git(repo, "rev-parse", "HEAD")
    _git(repo, "push", "origin", "HEAD:feat/cad-031-accept")
    _git(repo, "checkout", "pilot-develop")
    _git(repo, "merge", "--no-ff", head63, "-m", "Merge PR 63")
    merge63 = _git(repo, "rev-parse", "HEAD")
    _git(repo, "push", "origin", "pilot-develop")
    state = load_campaign(repo, "phase13")
    sprint = state["sprints"][0]
    sprint["pr_number"] = 62
    sprint["pr_url"] = "https://example.test/pull/62"
    sprint["branch"] = "feat/cad-031-adr"
    sprint["status"] = "active"
    _save(repo, state)
    gh = _multi_pr_gh(root)
    _write_pr_json(
        root,
        62,
        head62,
        merge62,
        branch="feat/cad-031-adr",
        url="https://example.test/pull/62",
    )
    _write_pr_json(
        root,
        63,
        head63,
        merge63,
        branch="feat/cad-031-accept",
        url="https://example.test/pull/63",
    )
    return repo, gh, head62, merge62, head63, merge63


def _multi_pr_gh(root: Path) -> str:
    path = root / "fake_gh.py"
    path.write_text(
        """#!/usr/bin/env python3
import json
import sys
from pathlib import Path

store_root = Path(__file__).resolve().parent
args = sys.argv[1:]
if args[:2] != ["pr", "view"]:
    raise SystemExit(f"unexpected gh args: {args}")
number = int(args[2])
payload = json.loads((store_root / f"pr-{number}.json").read_text(encoding="utf-8"))
print(json.dumps(payload))
""",
        encoding="utf-8",
    )
    path.chmod(0o755)
    return str(path)


def _write_pr_json(
    root: Path,
    number: int,
    head: str,
    merge_sha: str,
    *,
    branch: str | None = None,
    url: str | None = None,
    rollup: list[object] | None = None,
) -> None:
    if branch is None:
        branch = f"feat/cad-031-{'adr' if number == 62 else 'accept'}"
    if url is None:
        url = f"https://example.test/pull/{number}"
    if rollup is None:
        rollup = []
    (root / f"pr-{number}.json").write_text(
        json.dumps(
            {
                "state": "MERGED",
                "baseRefName": "pilot-develop",
                "headRefOid": head,
                "headRefName": branch,
                "mergeCommit": {"oid": merge_sha},
                "statusCheckRollup": rollup,
                "url": url,
            }
        ),
        encoding="utf-8",
    )


def _na_evidence(
    state: dict[str, object],
    sprint: dict[str, object],
    pr_number: int,
    head_sha: str,
    merge_sha: str,
    repo: Path,
) -> dict[str, object]:
    changed = sorted(_changed_files_for_pr(repo, head_sha, merge_sha, state))
    workflows = [name for name, _patterns in collect_workflow_path_filters(repo)]
    ts = datetime.now(timezone.utc).isoformat()
    return {
        "campaign_id": state["campaign_id"],
        "sprint": str(sprint["number"]),
        "pr_number": pr_number,
        "pr_url": f"https://example.test/pull/{pr_number}",
        "head_sha": head_sha,
        "merge_sha": merge_sha,
        "changed_files": changed,
        "workflows_inspected": workflows,
        "workflow_match_explanation": "No workflow path filter matches the docs-only diff.",
        "spec_validation_refs": ["CAD-031 SPEC §8"],
        "non_ci_validations": [
            {"command": "python3 -m unittest", "exit_code": 0, "cwd": str(repo)},
        ],
        "independent_review_verdicts": [
            {"stage": "pre-pr", "verdict": "APPROVED"},
            {"stage": "post-pr", "verdict": "APPROVED"},
        ],
        "actor_id": "validator",
        "approver_id": "approver",
        "timestamp": ts,
        "rationale": "Docs-only acceptance PR; compiler CI workflows do not apply.",
        "behavior_bearing": False,
    }


if __name__ == "__main__":
    unittest.main()