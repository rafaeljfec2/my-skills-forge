"""Regression fixture: original PR, supplemental acceptance PR, CI not_applicable."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from campaign_fixture import _git, _init_remote_repo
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
from connexto_workflow.campaign_recovery import (
    _changed_files_for_pr,
    evidence_ci_disposition_path,
)
from connexto_workflow.campaign_store import _save
from connexto_workflow.campaign_workflow_paths import collect_pr_workflow_inventory
from connexto_workflow.errors import PolicyError

CAMPAIGN_ID = "demo-campaign"
ORIGINAL_PR = 10
ACCEPTANCE_PR = 11
SPRINT_A = "010"
SPRINT_B = "011"
BRANCH_ORIGINAL = "feat/cad-010-docs"
BRANCH_ACCEPTANCE = "feat/cad-010-accept"

QUEUE_PLAN = f"""### Sprint {SPRINT_A} — Docs slice

**Feature:** CAD-010 · **Branch:** {BRANCH_ORIGINAL}

1. **T1 — spec.** AC: spec
2. **T2 — docs.** AC: docs
3. **T3 — review.** AC: review
4. **T4 — close.** AC: close

### Sprint {SPRINT_B} — Follow-up

**Feature:** CAD-011 · **Branch:** feat/cad-011-next

1. **T1 — a.** AC: a
2. **T2 — b.** AC: b
3. **T3 — c.** AC: c
4. **T4 — d.** AC: d
"""


class AcceptancePrRecoveryTests(unittest.TestCase):
    def test_legacy_commands_still_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            repo, gh, head_orig, merge_orig, _h_acc, _m_acc = _recovery_repo(root)
            with self.assertRaises(PolicyError):
                register_existing_pull_request(
                    repo,
                    CAMPAIGN_ID,
                    sprint=SPRINT_A,
                    pull_request=ACCEPTANCE_PR,
                    gh_bin=gh,
                )
            _write_pr_json(root, ORIGINAL_PR, head_orig, merge_orig, rollup=[])
            with self.assertRaises(PolicyError):
                reassociate_merged_head(
                    repo,
                    CAMPAIGN_ID,
                    sprint=SPRINT_A,
                    pull_request=ORIGINAL_PR,
                    head_sha=head_orig,
                    merge_sha=merge_orig,
                    gh_bin=gh,
                )

    def test_acceptance_recovery_closes_sprint(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            repo, gh, head_orig, _merge_orig, head_acc, merge_acc = _recovery_repo(root)
            _write_pr_json(root, ACCEPTANCE_PR, head_acc, merge_acc, rollup=[])
            register_acceptance_pull_request(
                repo,
                CAMPAIGN_ID,
                sprint=SPRINT_A,
                pull_request=ACCEPTANCE_PR,
                relation="acceptance",
                rationale="Supplemental PR carries the merged integration outcome.",
                actor_id="operator",
                gh_bin=gh,
            )
            state = load_campaign(repo, CAMPAIGN_ID)
            sprint = state["sprints"][0]
            self.assertEqual(sprint["pr_number"], ORIGINAL_PR)
            self.assertEqual(len(sprint["acceptance_prs"]), 1)
            self.assertEqual(sprint["acceptance_prs"][0]["pr_number"], ACCEPTANCE_PR)
            evidence = _na_evidence(state, sprint, ACCEPTANCE_PR, head_acc, merge_acc, repo)
            rel = (
                evidence_ci_disposition_path(repo, CAMPAIGN_ID, ACCEPTANCE_PR)
                .relative_to(repo)
                .as_posix()
            )
            evidence_path = repo / rel
            evidence_path.parent.mkdir(parents=True, exist_ok=True)
            evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
            record_ci_disposition(
                repo,
                CAMPAIGN_ID,
                sprint=SPRINT_A,
                pull_request=ACCEPTANCE_PR,
                classification="not_applicable",
                actor_id="validator",
                approver_id="approver",
                evidence_path=rel,
                gh_bin=gh,
            )
            dispositions = load_campaign(repo, CAMPAIGN_ID)["sprints"][0]["ci_dispositions"]
            self.assertEqual(dispositions[str(ACCEPTANCE_PR)]["classification"], "not_applicable")
            _git(repo, "checkout", head_acc)
            record_review(
                repo,
                CAMPAIGN_ID,
                stage="pre-pr",
                verdict="APPROVED",
                actor_id="pre-pr",
                session_id="session-pre",
            )
            record_review(
                repo,
                CAMPAIGN_ID,
                stage="post-pr",
                verdict="APPROVED",
                actor_id="post-pr",
                session_id="session-post",
            )
            closed = reassociate_acceptance_merged_head(
                repo,
                CAMPAIGN_ID,
                sprint=SPRINT_A,
                pull_request=ACCEPTANCE_PR,
                head_sha=head_acc,
                merge_sha=merge_acc,
                gh_bin=gh,
                actor_id="operator",
            )
            self.assertEqual(closed["sprints"][0]["status"], "merged")
            self.assertEqual(closed["sprints"][0]["pr_number"], ORIGINAL_PR)
            self.assertIsNone(closed["current_sprint"])
            report = reconcile(repo, CAMPAIGN_ID, gh_bin=gh)
            self.assertTrue(report["sprints"][0]["merge_on_integration"])
            self.assertEqual(report["sprints"][1]["status"], "pending")

    def test_unconditional_workflow_rejects_not_applicable(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            repo, gh, _ho, _mo, head_acc, merge_acc = _recovery_repo(root)
            workflows = repo / ".github" / "workflows"
            (workflows / "global-ci.yml").write_text(
                """name: global-ci
on:
  pull_request:
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - run: echo global
""",
                encoding="utf-8",
            )
            register_acceptance_pull_request(
                repo,
                CAMPAIGN_ID,
                sprint=SPRINT_A,
                pull_request=ACCEPTANCE_PR,
                relation="acceptance",
                rationale="acceptance",
                actor_id="operator",
                gh_bin=gh,
            )
            state = load_campaign(repo, CAMPAIGN_ID)
            sprint = state["sprints"][0]
            evidence = _na_evidence(state, sprint, ACCEPTANCE_PR, head_acc, merge_acc, repo)
            rel = (
                evidence_ci_disposition_path(repo, CAMPAIGN_ID, ACCEPTANCE_PR)
                .relative_to(repo)
                .as_posix()
            )
            evidence_path = repo / rel
            evidence_path.parent.mkdir(parents=True, exist_ok=True)
            evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
            with self.assertRaises(PolicyError):
                record_ci_disposition(
                    repo,
                    CAMPAIGN_ID,
                    sprint=SPRINT_A,
                    pull_request=ACCEPTANCE_PR,
                    classification="not_applicable",
                    actor_id="validator",
                    approver_id="approver",
                    evidence_path=rel,
                    gh_bin=gh,
                )

    def test_empty_rollup_without_na_stays_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            repo, gh, _ho, _mo, head_acc, merge_acc = _recovery_repo(root)
            _write_pr_json(root, ACCEPTANCE_PR, head_acc, merge_acc, rollup=[])
            register_acceptance_pull_request(
                repo,
                CAMPAIGN_ID,
                sprint=SPRINT_A,
                pull_request=ACCEPTANCE_PR,
                relation="acceptance",
                rationale="acceptance",
                actor_id="operator",
                gh_bin=gh,
            )
            _git(repo, "checkout", head_acc)
            record_review(
                repo,
                CAMPAIGN_ID,
                stage="pre-pr",
                verdict="APPROVED",
                actor_id="pre-pr",
                session_id="session-pre",
            )
            record_review(
                repo,
                CAMPAIGN_ID,
                stage="post-pr",
                verdict="APPROVED",
                actor_id="post-pr",
                session_id="session-post",
            )
            with self.assertRaises(PolicyError):
                reassociate_acceptance_merged_head(
                    repo,
                    CAMPAIGN_ID,
                    sprint=SPRINT_A,
                    pull_request=ACCEPTANCE_PR,
                    head_sha=head_acc,
                    merge_sha=merge_acc,
                    gh_bin=gh,
                )


def _recovery_repo(root: Path) -> tuple[Path, str, str, str, str, str]:
    repo, _bare = _init_remote_repo(root)
    workflows = repo / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "scoped-ci.yml").write_text(
        """name: scoped-ci
on:
  pull_request:
    paths:
      - "services/**"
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
        campaign_id=CAMPAIGN_ID,
        plan_text=QUEUE_PLAN,
        integration_branch="pilot-develop",
        release_branch="main",
        protect_branches=["develop"],
    )
    open_sprint(repo, CAMPAIGN_ID, SPRINT_A)
    docs = repo / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "note-original.md").write_text("original\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "docs: original note")
    head_orig = _git(repo, "rev-parse", "HEAD")
    _git(repo, "push", "origin", f"HEAD:{BRANCH_ORIGINAL}")
    _git(repo, "checkout", "pilot-develop")
    _git(repo, "merge", "--no-ff", head_orig, "-m", "merge original pull request")
    merge_orig = _git(repo, "rev-parse", "HEAD")
    _git(repo, "push", "origin", "pilot-develop")
    _git(repo, "checkout", "-b", BRANCH_ACCEPTANCE)
    (docs / "note-acceptance.md").write_text("accepted\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "docs: acceptance note")
    head_acc = _git(repo, "rev-parse", "HEAD")
    _git(repo, "push", "origin", f"HEAD:{BRANCH_ACCEPTANCE}")
    _git(repo, "checkout", "pilot-develop")
    _git(repo, "merge", "--no-ff", head_acc, "-m", "merge acceptance pull request")
    merge_acc = _git(repo, "rev-parse", "HEAD")
    _git(repo, "push", "origin", "pilot-develop")
    state = load_campaign(repo, CAMPAIGN_ID)
    sprint = state["sprints"][0]
    sprint["pr_number"] = ORIGINAL_PR
    sprint["pr_url"] = f"https://example.test/pull/{ORIGINAL_PR}"
    sprint["branch"] = BRANCH_ORIGINAL
    sprint["status"] = "active"
    _save(repo, state)
    gh = _multi_pr_gh(root)
    _write_pr_json(
        root,
        ORIGINAL_PR,
        head_orig,
        merge_orig,
        branch=BRANCH_ORIGINAL,
        url=f"https://example.test/pull/{ORIGINAL_PR}",
    )
    _write_pr_json(
        root,
        ACCEPTANCE_PR,
        head_acc,
        merge_acc,
        branch=BRANCH_ACCEPTANCE,
        url=f"https://example.test/pull/{ACCEPTANCE_PR}",
    )
    return repo, gh, head_orig, merge_orig, head_acc, merge_acc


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
        branch = BRANCH_ORIGINAL if number == ORIGINAL_PR else BRANCH_ACCEPTANCE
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
    workflows = [name for name, _patterns in collect_pr_workflow_inventory(repo)]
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
        "spec_validation_refs": ["sprint execution plan acceptance criteria"],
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
        "rationale": "Docs-only acceptance PR; scoped CI workflows do not apply.",
        "behavior_bearing": False,
    }


if __name__ == "__main__":
    unittest.main()