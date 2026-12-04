# ADR-002: Short durable agent artifacts

- **Date**: 2026-12-04
- **Status**: Accepted
- **Deciders**: Maintainer (my-skills-forge)
- **Tags**: agents, sdd, artifacts, xp, token-economy

## Context and Problem Statement

Industry discussion mixes three ideas: heavy Spec-Driven Development (large specs, external Plan Mode, ticket factories), model-vendor guidance that planning increasingly happens inside the agent loop, and evidence that extra agent instructions do not systematically improve success but raise inference cost. This forge already enforces TDD, evidence, and independent review (`senior-code-review-judge`). The gap was an explicit doctrine for **what must be written down**, **what is scaffolding**, and **how much ceremony** agents need without compensating for model limits with ever-larger process documents.

## Decision Drivers

- Preserve non-inferable requirements, session handoffs, and judge-ready acceptance criteria
- Let the agent plan implementation inside the loop (XP-style short cycles) when intent is clear
- Keep AX-01/LIM-02 (no skipped delivery phases), TDD (AX-06), and Phase 7 judge (AX-05/LIM-11)
- Align with ADR-001 (execution-unit sizing) and [skill-shape.md](../../references/skill-shape.md) (thin orchestrators; load references on demand)
- Reduce instruction surface: replace verbose rules, do not stack conflicting guidance

## Considered Options

- **A** — Full external SDD artifacts for every change (large SPEC + plan + file-level tasks)
- **B** — No persisted artifacts; chat-only pair programming
- **C** — Short **durable** intent + verification; **scaffolding** for plan/tasks/tags; explore→implement in the agent loop (chosen)

## Decision Outcome

Chosen option: **C**.

### Durable artifact (per execution unit)

Write and keep only what verification and handoffs require:

1. **Behavior** — observable outcome (what)
2. **Out of scope / constraints** — non-inferable limits (why / boundaries)
3. **Evidence** — Claim, Success type, Evidence path, **Budget**, Affordance if needed ([evidence-and-loop.md](../../skills/engineering/sdd-workflow/references/evidence-and-loop.md))

Do **not** put file-by-file implementation tutorials or layer tickets in the durable artifact. Blast-radius file lists belong in Intake **scaffolding**, not as execution tickets.

### Scaffolding (may archive after DONE)

- Connexto `plan.md` (Decision, Test strategy, frozen `## Acceptance criteria` for engine)
- `tasks.md` open items
- Phase tags only at **closed** gates (see `pipeline-phases.md`)

### Process that stays

- Sequential pipeline (full or trivial map) — AX-01 / LIM-02
- Red→Green when applicable — AX-06
- Independent spec review on non-trivial deliveries — AX-03
- Phase 7 Step 3 judge before PR/done — AX-05

### Explicit non-goals

- Mandatory external Plan Mode or token÷150k ticket formulas
- “Vibe coding” without tests or judge for behavior-changing work
- Pasting ADR or contract bodies into `SKILL.md` (pointers only)

### Positive Consequences

- Same explore→plan→code sequence as vendor playbooks, with smaller written intent
- Tests and judge criteria stay traceable to a short spec
- Scaffolding can die after delivery; tests and ADRs survive

### Negative Consequences

- Planners must classify durable vs scaffolding correctly
- Docs-only work needs explicit trivial predicate or full pipeline — no ambiguous middle

## Pros and Cons of the Options

### C — Short durable + scaffolding — Chosen

- + Matches pair-programming autonomy with XP feedback loops
- + Supports delegation and `Agent-as-a-Judge` with written claims
- - Requires discipline to shrink replaced prose in skills, not only add ADRs

### A — Heavy SDD

- + Strong handoff for huge teams
- - High instruction cost; overlaps agent internal planning; conflicts with ETH-style findings

### B — Chat-only

- + Lowest ceremony
- - Fails session handoffs, hidden business rules, and judge criteria

## Links

- Operational contract: [../../references/agent-artifact-contract.md](../../references/agent-artifact-contract.md)
- Execution units: [ADR-001](ADR-001-agent-execution-unit-sizing.md), [../../references/agent-execution-unit.md](../../references/agent-execution-unit.md)
- SDD workflow: [../../skills/engineering/sdd-workflow/SKILL.md](../../skills/engineering/sdd-workflow/SKILL.md)
- Trivial predicate: [../../skills/engineering/sdd-workflow/references/trivial-fallback.md](../../skills/engineering/sdd-workflow/references/trivial-fallback.md)