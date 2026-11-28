"""Fail-closed recovery for supplemental acceptance PRs and CI dispositions."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from connexto_workflow.campaign_audit import append_campaign_audit, audit_path
from connexto_workflow.campaign_pr_view import (
    CI_CLASSIFICATIONS,
    require_green_rollup,
    require_sha,
    rollup_is_green,
    view_pull_request,
)
from connexto_workflow.campaign_store import (
    _git,
    _is_ancestor,
    _names,
    _save,
    _sprint,
    ensure_sprint_extensions,
    load_campaign,
)
from connexto_workflow.campaign_workflow_paths import (
    any_workflow_matches_files,
    collect_pr_workflow_inventory,
)
from connexto_workflow.engine_support import is_inside
from connexto_workflow.errors import PolicyError, WorkflowError

_NA_REQUIRED = (
    "campaign_id",
    "sprint",
    "pr_number",
    "pr_url",
    "head_sha",
    "merge_sha",
    "changed_files",
    "workflows_inspected",
    "workflow_match_explanation",
    "spec_validation_refs",
    "non_ci_validations",
    "independent_review_verdicts",
    "actor_id",
    "approver_id",
    "timestamp",
    "rationale",
)


def register_acceptance_pull_request(
    repo: Path,
    campaign_id: str,
    *,
    sprint: str,
    pull_request: int,
    relation: str,
    rationale: str,
    actor_id: str,
    gh_bin: str,
) -> dict[str, object]:
    if relation not in {"acceptance", "replacement"}:
        raise PolicyError("relation must be acceptance or replacement")
    if not rationale.strip():
        raise PolicyError("rationale is required")
    if not actor_id.strip():
        raise PolicyError("actor_id is required")
    _git(repo, ["fetch", "origin"])
    state = load_campaign(repo, campaign_id)
    if state.get("current_sprint") != sprint:
        raise PolicyError("registration applies only to the active sprint")
    current = _sprint(state, sprint)
    if current.get("status") != "active":
        raise PolicyError("sprint is not active")
    original = current.get("pr_number")
    if not isinstance(original, int):
        raise PolicyError("original pull request number is missing")
    if pull_request == original:
        raise PolicyError("acceptance pull request must differ from the original")
    ensure_sprint_extensions(current)
    payload = view_pull_request(repo, gh_bin, pull_request)
    state_name = payload.get("state")
    if state_name not in {"OPEN", "MERGED"}:
        raise PolicyError("pull request must be OPEN or MERGED")
    if payload.get("baseRefName") != state.get("integration_branch"):
        raise PolicyError("pull request base is not the integration branch")
    head_ref = payload.get("headRefName")
    if not isinstance(head_ref, str) or not head_ref.strip():
        raise PolicyError("pull request head branch is missing")
    branch = head_ref.strip()
    refused = {
        str(state["integration_branch"]),
        str(state["release_branch"]),
        *_names(state, "protected_branches"),
    }
    if branch in refused:
        raise PolicyError("pull request head branch collides with a protected branch")
    url = payload.get("url")
    if not isinstance(url, str) or not url.strip():
        raise PolicyError("pull request URL is missing")
    head_sha = payload.get("headRefOid")
    if not isinstance(head_sha, str):
        raise PolicyError("pull request head is missing")
    merge_sha: str | None = None
    if state_name == "MERGED":
        merge_commit = payload.get("mergeCommit")
        if not isinstance(merge_commit, dict):
            raise PolicyError("pull request merge commit is missing")
        observed = merge_commit.get("oid")
        if not isinstance(observed, str):
            raise PolicyError("pull request merge commit is missing")
        require_sha(observed, "merge")
        merge_sha = observed
        integration = f"origin/{state['integration_branch']}"
        if not _is_ancestor(repo, head_sha, merge_sha):
            raise PolicyError("pull request head is not contained in the merge commit")
        if not _is_ancestor(repo, merge_sha, integration):
            raise PolicyError("merge commit is not on the integration branch")
    acceptance_list = current["acceptance_prs"]
    assert isinstance(acceptance_list, list)
    for item in acceptance_list:
        if not isinstance(item, dict):
            continue
        existing = item.get("pr_number")
        if existing != pull_request:
            if relation == "replacement" and item.get("relation") == "replacement":
                raise PolicyError("conflicting replacement pull request association")
            continue
        if (
            item.get("relation") == relation
            and item.get("head_sha") == head_sha
            and item.get("merge_sha") == merge_sha
        ):
            return state
        raise PolicyError("conflicting acceptance pull request association")
    record = {
        "relation": relation,
        "pr_number": pull_request,
        "pr_url": url.strip(),
        "branch": branch,
        "head_sha": head_sha,
        "merge_sha": merge_sha,
        "base_ref": str(state["integration_branch"]),
        "registered_at": datetime.now(timezone.utc).isoformat(),
        "actor_id": actor_id,
        "rationale": rationale.strip(),
    }
    acceptance_list.append(record)
    append_campaign_audit(
        repo,
        campaign_id,
        action="register_acceptance_pr",
        actor_id=actor_id,
        sprint=sprint,
        details={"pr_number": pull_request, "relation": relation, "head_sha": head_sha},
    )
    _save(repo, state)
    return state


def record_ci_disposition(
    repo: Path,
    campaign_id: str,
    *,
    sprint: str,
    pull_request: int,
    classification: str,
    actor_id: str,
    approver_id: str,
    evidence_path: str | None,
    gh_bin: str,
) -> dict[str, object]:
    if classification not in CI_CLASSIFICATIONS:
        raise PolicyError("invalid CI classification")
    if not actor_id.strip() or not approver_id.strip():
        raise PolicyError("actor_id and approver_id are required")
    if actor_id == approver_id:
        raise PolicyError("approver must differ from actor")
    _git(repo, ["fetch", "origin"])
    state = load_campaign(repo, campaign_id)
    if state.get("current_sprint") != sprint:
        raise PolicyError("CI disposition applies only to the active sprint")
    current = _sprint(state, sprint)
    ensure_sprint_extensions(current)
    if not _pr_belongs_to_sprint(current, pull_request):
        raise PolicyError("pull request is not associated with this sprint")
    payload = view_pull_request(repo, gh_bin, pull_request)
    head_sha = payload.get("headRefOid")
    if not isinstance(head_sha, str):
        raise PolicyError("pull request head is missing")
    merge_sha: str | None = None
    if payload.get("state") == "MERGED":
        merge_commit = payload.get("mergeCommit")
        if isinstance(merge_commit, dict) and isinstance(merge_commit.get("oid"), str):
            merge_sha = merge_commit.get("oid")
    dispositions = current["ci_dispositions"]
    assert isinstance(dispositions, dict)
    key = str(pull_request)
    if classification == "not_applicable":
        if not evidence_path or not evidence_path.strip():
            raise PolicyError("not_applicable requires evidence_path")
        rel = evidence_path.strip()
        abs_path = _campaign_evidence_file(repo, campaign_id, rel)
        evidence = json.loads(abs_path.read_text(encoding="utf-8"))
        if not isinstance(evidence, dict):
            raise PolicyError("evidence must be a JSON object")
        _validate_na_evidence(evidence, state, sprint, pull_request, url=str(payload.get("url")))
        changed = sorted(_changed_files_for_pr(repo, head_sha, merge_sha, state))
        declared = evidence.get("changed_files")
        if not isinstance(declared, list) or sorted(str(x) for x in declared) != changed:
            raise PolicyError("changed_files inventory does not match the repository")
        if evidence.get("behavior_bearing") is not False:
            raise PolicyError("behavior_bearing must be false for not_applicable")
        workflow_hits = any_workflow_matches_files(repo, changed)
        if workflow_hits:
            raise PolicyError(
                f"workflow path filters match changed files: {', '.join(workflow_hits)}"
            )
        inventory = collect_pr_workflow_inventory(repo)
        unconditional = [name for name, patterns in inventory if not patterns]
        if unconditional:
            raise PolicyError(
                "not_applicable rejected: unconditional pull_request workflows: "
                + ", ".join(unconditional)
            )
        inspected = evidence.get("workflows_inspected")
        if not isinstance(inspected, list):
            raise PolicyError("workflows_inspected is required")
        _require_workflows_declared(inspected, inventory)
    elif classification == "success":
        require_green_rollup(payload)
    elif classification in {"failure", "pending"}:
        rollup = payload.get("statusCheckRollup")
        if not isinstance(rollup, list):
            raise PolicyError("statusCheckRollup is missing")
    elif classification == "missing":
        rollup = payload.get("statusCheckRollup")
        if isinstance(rollup, list) and rollup and rollup_is_green(payload):
            raise PolicyError("missing classification conflicts with green checks")
    dispositions[key] = {
        "classification": classification,
        "evidence_path": evidence_path.strip() if evidence_path else None,
        "head_sha": head_sha,
        "merge_sha": merge_sha,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "actor_id": actor_id,
        "approver_id": approver_id,
    }
    append_campaign_audit(
        repo,
        campaign_id,
        action="record_ci_disposition",
        actor_id=actor_id,
        sprint=sprint,
        details={"pr_number": pull_request, "classification": classification, "head_sha": head_sha},
    )
    _save(repo, state)
    return state


def reassociate_acceptance_merged_head(
    repo: Path,
    campaign_id: str,
    *,
    sprint: str,
    pull_request: int,
    head_sha: str,
    merge_sha: str,
    gh_bin: str,
    actor_id: str = "cdw",
) -> dict[str, object]:
    require_sha(head_sha, "head")
    require_sha(merge_sha, "merge")
    _git(repo, ["fetch", "origin"])
    state = load_campaign(repo, campaign_id)
    if state.get("current_sprint") != sprint:
        raise PolicyError("reassociation applies only to the active sprint")
    current = _sprint(state, sprint)
    if current.get("status") != "active":
        raise PolicyError("sprint is not active")
    ensure_sprint_extensions(current)
    entry = _acceptance_entry(current, pull_request)
    if entry is None:
        raise PolicyError("pull request is not a registered acceptance pull request")
    if current.get("pr_number") == pull_request:
        raise PolicyError("use campaign-reassociate-head for the original pull request")
    payload = view_pull_request(repo, gh_bin, pull_request)
    if payload.get("state") != "MERGED":
        raise PolicyError("pull request is not merged")
    if payload.get("baseRefName") != state.get("integration_branch"):
        raise PolicyError("pull request base is not the integration branch")
    if payload.get("headRefOid") != head_sha:
        raise PolicyError("pull request head does not match the requested head")
    merge_commit = payload.get("mergeCommit")
    observed_merge = merge_commit.get("oid") if isinstance(merge_commit, dict) else None
    if observed_merge != merge_sha:
        raise PolicyError("pull request merge commit does not match the requested merge")
    integration = f"origin/{state['integration_branch']}"
    if not _is_ancestor(repo, head_sha, merge_sha):
        raise PolicyError("requested head is not contained in the merge commit")
    if not _is_ancestor(repo, merge_sha, integration):
        raise PolicyError("merge commit is not on the integration branch")
    _require_review_for_head(current, "pre-pr", head_sha)
    _require_review_for_head(current, "post-pr", head_sha)
    _require_distinct_reviewers(current)
    _require_closeout_ci(current, pull_request, payload)
    branch = entry.get("branch")
    if isinstance(branch, str):
        remote_head = _git(repo, ["rev-parse", "--verify", "--quiet", f"origin/{branch}"])
        if remote_head.returncode != 0 or remote_head.stdout.strip() != head_sha:
            raise PolicyError("origin branch tip does not match the requested head")
    entry["merge_sha"] = merge_sha
    entry["head_sha"] = head_sha
    current["head_sha"] = head_sha
    current["merge_sha"] = merge_sha
    current["closeout_pr_number"] = pull_request
    current["status"] = "merged"
    if state.get("current_sprint") == sprint:
        state["current_sprint"] = None
    if not actor_id.strip():
        raise PolicyError("actor_id is required")
    append_campaign_audit(
        repo,
        campaign_id,
        action="reassociate_acceptance_head",
        actor_id=actor_id,
        sprint=sprint,
        details={"pr_number": pull_request, "head_sha": head_sha, "merge_sha": merge_sha},
    )
    _save(repo, state)
    return state


def _pr_belongs_to_sprint(sprint: dict[str, object], pull_request: int) -> bool:
    if sprint.get("pr_number") == pull_request:
        return True
    return _acceptance_entry(sprint, pull_request) is not None


def _acceptance_entry(sprint: dict[str, object], pull_request: int) -> dict[str, object] | None:
    items = sprint.get("acceptance_prs")
    if not isinstance(items, list):
        return None
    for item in items:
        if isinstance(item, dict) and item.get("pr_number") == pull_request:
            return item
    return None


def _require_closeout_ci(sprint: dict[str, object], pull_request: int, payload: dict[str, object]) -> None:
    dispositions = sprint.get("ci_dispositions")
    if not isinstance(dispositions, dict):
        raise PolicyError("CI disposition is missing")
    record = dispositions.get(str(pull_request))
    if not isinstance(record, dict):
        raise PolicyError("CI disposition is missing")
    classification = record.get("classification")
    head = payload.get("headRefOid")
    if not isinstance(head, str) or record.get("head_sha") != head:
        raise PolicyError("CI disposition head does not match the pull request head")
    if classification == "success":
        require_green_rollup(payload)
        return
    if classification == "not_applicable":
        if not record.get("evidence_path"):
            raise PolicyError("not_applicable evidence is missing")
        if payload.get("state") == "MERGED":
            merge_commit = payload.get("mergeCommit")
            observed = merge_commit.get("oid") if isinstance(merge_commit, dict) else None
            if isinstance(observed, str) and record.get("merge_sha") != observed:
                raise PolicyError("CI disposition merge does not match the pull request merge")
        return
    raise PolicyError("CI disposition does not permit sprint closeout")


def _require_review_for_head(sprint: dict[str, object], stage: str, head_sha: str) -> None:
    reviews = sprint.get("reviews")
    if not isinstance(reviews, dict):
        raise PolicyError("sprint reviews are missing")
    review = reviews.get(stage)
    if not isinstance(review, dict):
        raise PolicyError(f"{stage} review is missing")
    if review.get("verdict") != "APPROVED":
        raise PolicyError(f"{stage} review is not APPROVED")
    if review.get("head_sha") != head_sha:
        raise PolicyError(f"{stage} review does not match the acceptance head")


def _require_distinct_reviewers(sprint: dict[str, object]) -> None:
    reviews = sprint.get("reviews")
    if not isinstance(reviews, dict):
        raise PolicyError("sprint reviews are missing")
    pre = reviews.get("pre-pr")
    post = reviews.get("post-pr")
    if not isinstance(pre, dict) or not isinstance(post, dict):
        raise PolicyError("both reviews are required")
    if pre.get("actor_id") == post.get("actor_id") or pre.get("session_id") == post.get("session_id"):
        raise PolicyError("post-PR review must use a different actor and session")


def _validate_na_evidence(
    evidence: dict[str, object],
    state: dict[str, object],
    sprint: str,
    pull_request: int,
    *,
    url: str,
) -> None:
    for key in _NA_REQUIRED:
        if key not in evidence or evidence[key] in (None, "", []):
            raise PolicyError(f"evidence field missing: {key}")
    if evidence.get("campaign_id") != state.get("campaign_id"):
        raise PolicyError("evidence campaign_id mismatch")
    if evidence.get("sprint") != sprint:
        raise PolicyError("evidence sprint mismatch")
    if evidence.get("pr_number") != pull_request:
        raise PolicyError("evidence pr_number mismatch")
    verdicts = evidence.get("independent_review_verdicts")
    if not isinstance(verdicts, list) or not verdicts:
        raise PolicyError("independent_review_verdicts is required")
    validations = evidence.get("non_ci_validations")
    if not isinstance(validations, list) or not validations:
        raise PolicyError("non_ci_validations is required")
    for item in validations:
        if not isinstance(item, dict) or item.get("exit_code") != 0:
            raise PolicyError("non_ci_validations must include exit_code 0")
    if evidence.get("approver_id") == evidence.get("actor_id"):
        raise PolicyError("evidence approver must differ from actor")
    if url and evidence.get("pr_url") and evidence.get("pr_url") != url:
        raise PolicyError("evidence pr_url mismatch")


def _require_workflows_declared(
    inspected: list[object],
    actual: list[tuple[str, list[str]]],
) -> None:
    declared = {item for item in inspected if isinstance(item, str)}
    for workflow, _ in actual:
        if workflow not in declared:
            raise PolicyError(f"workflows_inspected omits {workflow}")


def _changed_files_for_pr(
    repo: Path,
    head_sha: str,
    merge_sha: str | None,
    state: dict[str, object],
) -> set[str]:
    integration = str(state["integration_branch"])
    if merge_sha:
        diff = _git(repo, ["diff", "--name-only", f"{merge_sha}^", merge_sha])
        if diff.returncode != 0:
            diff = _git(repo, ["show", "--name-only", "--pretty=format:", merge_sha])
    else:
        diff = _git(repo, ["diff", "--name-only", f"origin/{integration}", head_sha])
    if diff.returncode != 0:
        raise WorkflowError("git diff failed")
    return {line for line in diff.stdout.splitlines() if line.strip()}


def evidence_ci_disposition_path(repo: Path, campaign_id: str, pr_number: int) -> Path:
    return audit_path(repo, campaign_id).parent / f"ci-disposition-pr-{pr_number}.json"


def _campaign_evidence_file(repo: Path, campaign_id: str, rel: str) -> Path:
    if rel.startswith("/") or "\\" in rel or rel.startswith("-"):
        raise PolicyError(f"refusing path: {rel}")
    parts = Path(rel).parts
    if ".." in parts:
        raise PolicyError(f"refusing path: {rel}")
    path = (repo / rel).resolve()
    repo_root = repo.resolve()
    if not is_inside(path, repo_root) or not path.is_file():
        raise PolicyError(f"refusing path: {rel}")
    evidence_root = (repo / ".connexto" / "campaigns" / campaign_id / "evidence").resolve()
    if not is_inside(path, evidence_root):
        raise PolicyError("evidence file must live under campaign evidence")
    return path