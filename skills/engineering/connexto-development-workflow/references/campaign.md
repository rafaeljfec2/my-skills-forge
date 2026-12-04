# Campaign queue

One campaign runs one sprint at a time. The parser reads the **root campaign execution plan** as its ordered queue source. Each registered sprint must contain exactly T1, T2, T3, and T4 (`campaign_parse.py` — fail-closed). Those labels are **queue slots**, not a requirement for four independent value deliveries. Tasks that ship behavior must pass [ADR-001](../../../../docs/adr/ADR-001-agent-execution-unit-sizing.md) sizing checks; reserved slots without behavior must be labeled `queue filler / no behavior` (see [agent-artifact-contract.md](../../../../references/agent-artifact-contract.md)). Campaign state is `.connexto/campaigns/<id>/state.json`. Demand state stays in `.connexto/runs/<id>/state.json`.

Keep these artifacts distinct:

- **Root campaign execution plan:** the parser input that registers sprint IDs, branches, task labels, and queue order. It is the only parser input; a per-sprint plan document does not register or reorder a sprint.
- **Per-sprint execution plan:** the detailed, approvable plan for one queue item. Its structure and language are defined by the target repository's own `AGENTS.md` and always-applied rules. Use the exact canonical template designated there.
- **Demand-level `plan.md`:** the generic SDD artifact stored in `.connexto/runs/<id>/`, created from this skill's `templates/plan.md`. It is not a substitute for the per-sprint execution plan.

The legacy `references/sprint-execution-plan.md` is retained only as a compatibility notice. It is not an active authoring template. Do not use its structure or language instruction when preparing a campaign sprint plan. If the target project has no canonical per-sprint template, mark the dependent plan `BLOCKED` instead of inventing one.

`CAD-NNN` is a `FEATURE` id. Omitted risk stays the FEATURE floor, `MEDIUM`. Do not pass a lower risk.

Sprint **Branch** values use a conventional prefix and a lowercase slug, for example `feat/cad-000-foundation`, `fix/bug-012-null-check`, or `docs/readme-index`. Allowed prefixes: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`, `hotfix`.

## Commands

- `campaign-init` reads the root campaign execution plan and records the operator attestation. It does not approve a language SPEC.
- `campaign-status` reloads the checkpoint.
- `campaign-open-sprint` fetches `origin` and refuses sprint N+1 until the previous sprint head is on `origin/<integration>`.
- `campaign-bind-branch` stores the feature branch before `plan_accepted` when `git.isolated_branch` is true.
- `campaign-record-review` stores `pre-pr` or `post-pr` against the current `HEAD`.
- `campaign-commit` commits on the active feature branch. `cdw commit` still obeys `git.allow_commit`.
- `campaign-open-pr` and `campaign-merge` accept only verdict `APPROVED` for the current `HEAD`, with no finding in `BLOCKING_SEVERITIES` for the demand risk. The post-PR actor and session must differ from the pre-PR pair. The merge target is the integration branch and is never the release branch.
- `campaign-register-pr` binds an already-created pull request to the active sprint when `gh pr view` reports `OPEN` or `MERGED`, the PR base is the integration branch, and the head branch is not protected. For `MERGED` PRs, checks must be present and green. It records `pr_number`, `pr_url`, and `branch` from the PR head ref. It does not create a PR, merge, set `head_sha`/`merge_sha`, clear `current_sprint`, or open the next sprint. Use this when a PR was opened outside `campaign-open-pr` so a later `campaign-reassociate-head` can match the checkpoint.

A local `merged` flag is not acceptance. `campaign-reconcile` reads the remote ref and, when a pull request number is known, `gh pr view`. It does not replace a stored `head_sha`.

- `campaign-reassociate-head` rebinds only the active sprint when `gh pr view` reports `MERGED`, the requested head equals both the PR head and `origin/<branch>`, that head is contained in the requested merge commit, and that merge commit is on `origin/<integration>`. Checks must be present and green. It records `head_sha`, `merge_sha`, and `status=merged`, then clears `current_sprint`. It does not merge, push, check out a branch, or open the next sprint. `campaign-reconcile` still has to set `merge_on_integration`.

### Supplemental acceptance PRs (recovery)

When the sprint checkpoint already references an **original** pull request but integration landed through a **different** merged PR (for example a superseding docs-only acceptance PR), the legacy register/reassociate commands remain **fail-closed**:

- `campaign-register-pr` still rejects a pull request number that differs from the checkpoint `pr_number`.
- `campaign-reassociate-head` still requires a non-empty green `statusCheckRollup` on the **original** PR. Missing or empty rollup is **not** success.

Use the recovery commands instead. They append data; they never erase the original `pr_number`, `pr_url`, or `branch`.

- `campaign-register-acceptance-pr` records a supplemental PR with `relation` `acceptance` or `replacement`. The new number must differ from the original. MERGED ancestry on `origin/<integration>` is verified; CI is **not** inferred here.
- `campaign-record-ci-disposition` stores an explicit classification per PR: `success`, `failure`, `pending`, `missing`, or `not_applicable`. **`not_applicable` is not `success`**. It requires a complete evidence JSON, an approver distinct from the actor, a `changed_files` inventory that matches `git`, and proof that no applicable workflow path filter matches the diff. A `gh` failure or incomplete evidence never becomes `not_applicable`. Evidence path convention: `.connexto/campaigns/<campaign_id>/evidence/ci-disposition-pr-<n>.json`.
- `campaign-reassociate-acceptance-head` closes the active sprint using a registered acceptance/replacement PR. Closeout requires reviews at the acceptance `head_sha` and a disposition of either green checks (`success`) or validated `not_applicable`. It sets `head_sha`/`merge_sha` from the acceptance PR, records `closeout_pr_number`, clears `current_sprint`, and does **not** open the next sprint.

`campaign-reconcile` still does not open the next sprint. It now attaches `remote_pr` for the original number (when present) and `remote_acceptance_prs` for supplemental acceptance/replacement PRs only. `merge_on_integration` follows the stored final `merge_sha` when that commit is on `origin/<integration>`.

Append-only audit events live at `.connexto/campaigns/<campaign_id>/evidence/campaign-audit.jsonl`.

Optional sprint fields (`schema_version` remains `1`): `acceptance_prs[]`, `ci_dispositions{}`, and `closeout_pr_number`. Absence or empty lists mean no supplemental evidence—not “CI passed”.

### Recovery example (conceptual)

1. Original PR **N** is registered on the sprint; merge landed elsewhere or checks are missing on **N**.
2. Register acceptance PR **M** (M ≠ N) with rationale.
3. Record `not_applicable` (or `success` when rollup is green) for **M** with evidence.
4. Record pre-pr and post-pr reviews at the acceptance head.
5. `campaign-reassociate-acceptance-head` for **M**, then `campaign-reconcile`.

## Execution plan

A sprint or governance-unblock execution plan uses the target repository's canonical sprint-plan template. Cursor Plan mode stays read-only. The approved plan becomes the Connexto PLAN artifacts; it does not open the sprint by itself. Do not author from the legacy [sprint-execution-plan.md](sprint-execution-plan.md) notice.
