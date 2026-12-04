# SDD Pipeline — 7 Phases (Detailed)

Canonical order: **Intake → SPEC → Review → Design → Test (Red) → Implementation (Green) → PR**

## Mandatory — No Phase Skipping

- **Every task that produces a diff** (code, tests, `*.md`, config, schema) MUST traverse all 7 phases in order.
- **No phase may be skipped, merged, shortened, or marked "N/A"** under any excuse ("it's a typo", "it's a small fix", "it's just docs", "the dev said hotfix") — unless the local rule defines a Trivial Fallback.
- **Zero `Edit` / `Write` on production files is permitted before**: (a) SPEC approved by the independent spec-review subagent (AX-03), and (b) failing-test evidence recorded in this run (AX-06, Phase 5 Red).
- **Pure conversation** (questions, explanations, exploration that produce NO diff) is outside the pipeline. The moment a diff is proposed, the pipeline starts at Phase 1.
- **Test-only edits** (adding/updating a test for existing behavior) still require Phase 5 Red: the new/updated test MUST fail first against current production code, or the assertion is explicitly documented as "already passing — regression guard" in the SPEC.
- **Docs-only / non-behavior config changes** follow the **full** 7 phases with lightweight SPEC and Review (1–2 paragraphs) **unless** they qualify for the [Trivial Fallback](trivial-fallback.md) **docs-config predicate** (≤3 non-generated doc/config files, no public-behavior change, all other trivial rules). That predicate omits Phase 2 SPEC and Phase 3 spec-review. When in doubt, use the full pipeline.
- **Judging a phase "unnecessary" is a protocol violation**, not an optimization. Run the phase. Do not stop to ask whether to skip it.

## Stop rule

Continue after the skill is triggered. Stop and ask the developer only when an inconsistency, or a doubt that would change the outcome, cannot be resolved from the repository or by the independent reviewer. Do not stop for confirmation, SPEC approval, or design approval. Destructive commands, secret files, force-push, and merge still wait for an explicit request (LIM-05, LIM-08, LIM-10, LIM-11).

## Phase declaration (gate tags only)

AX-01 / LIM-02 still require traversing the applicable pipeline (full or trivial). **Do not** require a phase tag on every intermediate edit or exploration message within the same phase.

Put the tag as the **first line** only when opening a material phase handoff or when a gate below requires literal text in the session:

| When | Tag (first line) |
|---|---|
| First diff-producing turn in a new project session after [Phase 0](phase-0-discovery.md) discovery | `[Phase 0 — Project Discovery]` once, then `[Phase 1 — Intake]` when Intake output starts |
| Opening a new delivery phase (1→2, 3→4, entering Red, entering Green, Phase 7) | `[Phase N — Name]` |
| Recording Red evidence | `[Phase 5 — Test (Red)]` (required; Phase 6 entry gate) |
| Spawning or summarizing the judge | `[Phase 7 — PR / Step 3 Review]` |
| Creating the PR after Step 3 `APPROVED` | `[Phase 7 — PR / Step 4 Create]` |

Pure conversation (no diff planned this turn) may use `[No-Phase — Conversation]` or omit a tag.

Missing a **gate** tag on the rows above is a protocol violation. Omitting tags on routine in-phase tool use is not.

## Phase 1 — Intake

**Goal**: Understand the task and produce structured intent.
**Gate**: Automatic. The triggering request is the intention. Continue unless a blocking doubt or inconsistency remains after reading the code.

Agent behavior:

1. Read the user request, goal, or work item — understand the **why** not just the **what**
2. Classify: feature / bug fix / refactor / schema migration / config / chore
3. Identify which workspace(s) / module(s) are affected
4. Map blast radius **mechanically** (AX-08):
   - Grep every function/type name to be created or modified — find ALL consumers codebase-wide
   - For new types: check shared packages first — import, never redefine
   - For modified interfaces: find ALL files that implement or depend on them
5. Challenge necessity: does an existing module/package already solve this?
6. Identify ambiguities. Resolve them from the repository (AX-08). Stop and ask only when a remaining doubt or inconsistency would change the outcome.
7. Deepwork screen — apply the ≥2-criteria brake in [evidence-and-loop.md](evidence-and-loop.md). If met, mark `DEEPWORK=yes` in the Intake output; otherwise leave unset

**Output**: List of files to touch with justification, blast radius map, classification, optional `DEEPWORK=yes`.

## Phase 2 — SPEC

**Goal**: Generate specification from intent + codebase analysis.
**Gate**: Automatic (proceeds to Review).

Agent behavior:

1. Analyze current codebase: schemas, services, modules, types, shared helpers
2. Anti-overengineering check: verify shared packages and existing utilities before creating new abstractions
3. Define: proposed changes, contracts, affected modules, edge cases, acceptance criteria
4. Verify every function/type in SPEC exists or is justified as new (AX-08)
5. Close with the mandatory **Evidence** block (Claim, Success type, Evidence path, Budget, Affordance?) per [evidence-and-loop.md](evidence-and-loop.md). A SPEC without this block is incomplete

## Phase 3 — Review

**Goal**: Validate SPEC for completeness and correctness.
**Gate**: Independent SPEC review by a **separate readonly subagent** with a fresh context (AX-03). The author does not approve the SPEC. On `APPROVED`, continue in the same run. No production code before that verdict.

Agent behavior:

1. Check SPEC completeness: are all affected files listed? Are edge cases covered?
2. Verify the Evidence block is present and coherent (Claim + Success type + path) — reject incomplete SPECs
3. Verify HARD RULE compliance (HR-01..06 + any local HRs in proposed code patterns)
4. Check for duplication: does similar logic already exist in shared packages or services?
5. Spawn the spec reviewer below. Do not declare `APPROVED` in the author context.
6. `APPROVED` → continue to Phase 4 immediately.
7. `NEEDS_FIX` → revise the SPEC and spawn a new readonly review. Do not ask the developer.
8. `STOP` → the finding is an inconsistency or an unresolved doubt. Stop and ask the developer. Do not implement.

### Spec reviewer spawn

```
subagent_type: "generalPurpose"
readonly: true
description: "Independent SPEC review"
```

The reviewer has not authored the SPEC. Prompt:

```
You have not authored this SPEC. Review it against the repository.
Do not edit files. Do not approve it as a favor.

Return exactly one verdict:
- APPROVED — the SPEC, evidence block, and blast radius match the code you read
- NEEDS_FIX — concrete spec defects the author can correct without a product decision
- STOP — one inconsistency or doubt that would change the outcome and cannot be resolved from the repository

## SPEC
<full SPEC, including the Evidence block>

## Intake
<classification, files, blast radius>
```

Record the verdict and subagent id in the session. A self-`APPROVED` SPEC is a protocol violation.

## Phase 4 — Design

**Goal**: Freeze decisions the implementer must not invent mid-flight. **Not** a file-by-file implementation tutorial.
**Gate**: Automatic. Continue to Phase 5 unless the design is inconsistent with the approved SPEC or a blocking doubt remains.

Agent behavior:

1. State architectural decisions and constraints that are **not** already in the approved SPEC (interfaces, migrations, new dependencies — justify per LIM-09)
2. Design contracts — `readonly` on all properties where applicable (HR-03)
3. Identify reuse from shared packages; reject duplicate abstractions (AX-08)
4. Order **risk** (data/auth/money surfaces first), not a mandated per-file edit sequence — the agent plans implementation inside the loop ([ADR-002](../../../../docs/adr/ADR-002-short-durable-artifacts.md))
5. For schema changes: migration approach only (tool/folder per project)
6. If `DEEPWORK=yes`: delivery boundaries with gate order; full independent judge stays at Phase 7 only ([evidence-and-loop.md](evidence-and-loop.md))

## Phase 5 — Test (Red Phase)

**Goal**: Write tests that FAIL because production code does not exist yet (AX-06).
**Gate**: Tests compile and FAIL (Red Phase confirmed). Record the failing output in this run (runner output or commit) under the tag `[Phase 5 — Test (Red)]`, then continue to Phase 6. Do not end the turn only to show that output.

Agent behavior:

1. Write tests FIRST — they MUST fail (AX-06)
2. Never modify a test to make it pass (AX-02, LIM-01)
3. Typed mocks — no `any` (AX-04, HR-02)
4. Test descriptions in English (HR-05)
5. Cover: happy path, edge cases, error scenarios, boundary conditions
6. Target the project's coverage threshold (HR-14, default 80% on new code)
7. Use the project's test runner (e.g., Vitest, Jest, node:test, pytest, etc.)
8. **Zero production `Edit`/`Write` is allowed in this phase.** Only test files and supporting test fixtures may be written.

## Phase 6 — Implementation (Green Phase)

**Goal**: Write production code that makes all Red Phase tests pass.
**Gate**: All tests pass + lint clean.

**Entry gate (MANDATORY):** Phase 6 begins ONLY after Red evidence exists in this run (runner output or commit hash), OR the SPEC contains a `TDD-EXCEPTION` accepted by the Phase 3 spec-review subagent. Starting Phase 6 without one of these two conditions is a protocol violation (AX-01, AX-06). Do not wait for a developer reply between Phase 5 and Phase 6.

Agent behavior enforces:

- HR-01: `??` for defaults
- HR-02: no `any`
- HR-03: `readonly` everywhere
- HR-04: ternary with `null` for conditional rendering
- HR-05: English in code, tests, identifiers, comments, logs
- HR-06: no redundant comments
- Cognitive complexity ≤ 15, one responsibility per function
- Guard clauses over nested conditionals
- Domain logic in services, not controllers
- Shared types in shared packages, not duplicated per app
- Node.js / language built-ins via explicit imports
- AX-07: divergence between code and SPEC is a bug — fix the code, not the SPEC

**Typed green loop + anti-theater:** follow [evidence-and-loop.md](evidence-and-loop.md) §§2–3. Criterion = SPEC Success type; max 3 attempts then escalate; generic suite green without establishing the Claim is not a Phase 6 pass.

## Phase 7 — PR

**Goal**: Create PR that passes all quality gates with independent reviewer approval.
**Gate**: PR created + reviewer APPROVED.

### Step 1 — Quality Gate (HR-13)

ALL must pass — no exceptions:

1. Typecheck (`tsc --noEmit` in TS, equivalent in other languages) per workspace
2. Lint (`pnpm lint` / `ruff` / `golangci-lint` / etc.)
3. Format check (`pnpm format --check` / `prettier --check` / equivalent)
4. Tests — full suite for modified workspaces, all green
5. Coverage check (per HR-14, default ≥ 80% on new code)
6. Build (production build, no errors)

If ANY check fails, return to Phase 6 and fix.

### Step 2 — Scope Check (HR-19)

Verify `git diff --name-only` contains ONLY task-related files. No out-of-scope changes.

### Step 3 — Independent Reviewer Subagent

Invoke **`senior-code-review-judge`** (required) via [reviewer-protocol.md](reviewer-protocol.md): spawn parameters, claim/evidence handoff, verdict mapping, conversational rounds, and resume templates. Hand off Claim + Evidence path + actual evidence result + diff + HR-13 per [evidence-and-loop.md](evidence-and-loop.md) §5.

Tag this turn `[Phase 7 — PR / Step 3 Review]` (HR-20).

**Forbidden substitutes** (none of these satisfy Step 3 / AX-05):

- Author self-review or checklist-only closeout
- `principal-engineering-workflow` alone (author hygiene after Phase 6 is allowed; it does **not** replace the judge)
- HR-13 quality gates alone, or a single `[Phase 7 — PR]` tag without a subagent
- Reading `senior-code-review-judge` inline in the implementer's context (no Task / no separate readonly subagent)

### Step 4 — Create PR

**Entry gate (MANDATORY):** Step 4 begins ONLY after a prior message in the same session carries `[Phase 7 — PR / Step 3 Review]` with an explicit subagent verdict `APPROVED` (or `NEEDS_FIX` resolved through re-review that returns `APPROVED`), reviewer output in the session, and HR-13 evidence. Cite `agentId` / round when Task was used. Opening a PR, pushing for merge, or tagging `[Phase 7 — PR / Step 4 Create]` without that gate is a protocol violation (LIM-11).

Tag this turn `[Phase 7 — PR / Step 4 Create]` only after the entry gate passes.

- **Title**: follow Conventional Commits (`feat:`, `fix:`, `chore:`, `refactor:`, etc.) or the project-specific convention defined in local rule
- **Branch**: follow the project-specific naming convention defined in local rule. Default fallback: `{type}/{short-slug}` (e.g., `feat/user-login`)
- **Body**: template with Description, Changes, Test Evidence, Reviewer Notes
- **Coverage**: per HR-14 (default ≥ 80% on new code)
- **Base branch**: as defined by the project (typically `main` or `develop`)

### Step 5 — Converge

**Entry gate:** Declare the SDD delivery "done" only after Step 3 `APPROVED`. Step 4 (Create PR) remains optional when the developer did not ask for a PR — Step 3 is still mandatory (LIM-11).

Report to dev:

1. **What changed** — files touched, why each was modified
2. **Review outcome** — reviewer verdict, rounds needed, issues found and fixed
3. **SDD compliance** — AX/HR/LIM adherence summary
4. **Decisions made** — non-obvious choices with rationale
5. **Risks** — what could break, edge cases considered
