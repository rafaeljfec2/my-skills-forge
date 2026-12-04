---
name: principal-engineering-workflow
description: >-
  Default engineering workflow for delivery-quality work. After every
  implementation (feature, bug fix, refactor), requires a meticulous self code
  review, concrete correction proposals, applying fixes, and validating with
  lint/tests/build before closing the task. Use whenever implementing code or
  shipping changes. Do not use for independent PR verdict without authoring
  (senior-code-review-judge), mandatory fresh-subagent business gate
  (business-rule-guardian), or STFlow tech-lead checklist
  (senior-code-reviewer-protocol).
---

# Principal engineering workflow

Mandatory closure after any implementation. Default bar for finished work. **XP
miolo:** TDD, short edit→test steps, continuous refactor ([refactoring.md](references/refactoring.md)).
SDD/Connexto supply short durable intent and proof envelope — not a substitute
for that loop.

## When not to use

- Persisted multi-step delivery state → `connexto-development-workflow`. Keep this skill as author hygiene during IMPLEMENT.
- Independent evidence-first PR review (no authoring) → `senior-code-review-judge`
- Active delivery under **`sdd-workflow`**, **Connexto**, or **`iterative-sdd-workflow`**:
  independent review MUST be a readonly subagent running **`senior-code-review-judge`**.
  This skill does **not** satisfy AX-05 or equivalent review gates.
- Business-rule gate in a fresh readonly subagent → `business-rule-guardian`

## When to apply

- Whenever you have **changed code** in response to a request
- Optional **author hygiene after SDD Phase 6** (self-review before the
  independent judge) — never **instead of** Phase 7 Step 3
- Before declaring the task **done** or asking for merge/PR **outside** an
  active SDD delivery (under SDD, Step 3 `APPROVED` is required first)
- When **`senior-code-review-judge` Step 8a** invokes this skill with a finding
  ledger: focus on those open findings, apply fixes, validate, and return status
  per finding id to the judge. Do **not** replace the judge’s independent verdict.

## Workflow (thin orchestrator)

1. **Careful self-review** — architecture/boundaries, correctness/edges, security, perf/observability, project standards, tests (English descriptions), lint/types/format. When authoring or refactoring, follow [references/refactoring.md](references/refactoring.md) (SOLID with evidence, Rule of Three, two hats, test safety net).
2. **Propose corrections** — critical / important / minor; what, where, why.
3. **Adjust the code** — apply safe fixes; confirm large/ambiguous ones with the user.
4. **Validate** — lint, build, tests in touched packages; IDE Problems on changed files.
5. **Reply** — senior staff **pair-programming** closeout in the user's language
   (Brazilian Portuguese by default): what we changed together, checks you ran,
   honest open risks, one natural next step. No ticket-bot or ASCII ledgers unless
   the user or a judge round explicitly asked; offer “detalhes técnicos” only when
   useful.

This skill is author hygiene only. It never replaces spawning `senior-code-review-judge` for delivery review. For auth/sensitive data, follow `application-security-expert`.

## What to avoid

- Closing with only "done" and no review/validation
- Changing `.env` or secrets without explicit user authorization

## Token economy

Keep the injectable surface small. This skill is the closure checklist; load sibling review skills only when their depth is required.
