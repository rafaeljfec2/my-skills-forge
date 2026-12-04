# Agent execution unit

Forge rule for sizing work given to AI agents. Decision records:
[ADR-001](../docs/adr/ADR-001-agent-execution-unit-sizing.md) (sizing),
[ADR-002](../docs/adr/ADR-002-short-durable-artifacts.md) (short durable intent).
Artifact contract: [agent-artifact-contract.md](agent-artifact-contract.md).

## Rule

**Do not split work by file, class, function, or token-count formulas.**
Split by the ability to **deliver and validate one functional unit**.

| Bound | Meaning |
|---|---|
| **Floor** | One coherent end-to-end outcome (behavior the agent can prove) |
| **Ceiling** | Still reviewable, reversible, and agent-reliable without inventing architecture |

Context-window size is **capacity**, not execution quality. A large window does not justify an unreviewable or under-specified run.

## Three layers

```text
Product / demand
  └─ SPEC (global intent — do not fragment understanding here)
       └─ Execution unit (vertical slice + check)
            └─ Validation (evidence path / green loop + independent review)
```

| Layer | Owns | Typical forge home |
|---|---|---|
| 1. Spec / product intent | Goal, constraints, architecture obligations, acceptance criteria | SDD SPEC; Connexto `spec.md` / `plan.md` |
| 2. Execution unit | One vertical, observable path the agent implements | Connexto `tasks.md` item; one SDD delivery; one iterative-sdd correction |
| 3. Validation & review | Claim-scoped checks, quality gates, independent judge | SDD evidence + Phase 7; Connexto VALIDATE + REVIEW |

## Five sizing checks

Before creating or merging execution units, all should be yes. If any is no, isolate the missing decision or dependency—do not carve by layer (controllers / services / repos) by default.

1. Can the agent load the context it needs (repo + approved SPEC + memory)?
2. Can it decide without open architecture that the SPEC should have frozen?
3. Can it implement an end-to-end behavior path?
4. Can it test that behavior with a reliable evidence path?
5. Can the result be reviewed and reverted without compromising other deliveries?

## Workflow mapping

| Situation | Prefer |
|---|---|
| Full feature / behavior change | `sdd-workflow` (SPEC global; one delivery = one execution unit unless checks fail) |
| Recoverable demand / campaign | `connexto-development-workflow` — each task a **small vertical slice with a check** |
| One approved correction | `iterative-sdd-workflow` — small, independently reviewable unit |
| Truly tiny, no public-behavior change | SDD [trivial fallback](../skills/engineering/sdd-workflow/references/trivial-fallback.md) |
| Diff too large or review fails | Re-slice; see principal-engineering `refactoring.md` (“step too large → revert and slice smaller”) |

## What token budgets govern (and what they do not)

| Concern | Where | Role |
|---|---|---|
| Injectable skill / rule surface | [skill-shape.md](skill-shape.md), `context-budget-guard` | Keep orchestrators thin; load references per step |
| Continuity across sessions | ai-memory (handoff, pages, observations) | Recover intent; **does not** restore model KV-cache |
| Product-task ticket count | **Not** a forge formula | No `estimated_tokens ÷ 150k → N tickets` rule |

Token estimates may be a **risk signal** (“this may exceed a reliable agent run”). They must not drive decomposition by themselves.

## Anti-patterns

- Six tickets for services / repos / controllers / tests / integrations / docs of one auth change, when one vertical slice would close the acceptance criteria
- One mega-run that mixes unresolved architectural forks with implementation
- Fragmenting the SPEC into the same shape as file-level tickets
- Assuming ai-memory or a 1M context window makes an unreviewable unit safe

## Planner note (Connexto)

When writing `tasks.md`, prefer fewer vertical tasks that each name a checkable outcome. Expand into more units only when a sizing check fails or when independent contracts must land separately.
