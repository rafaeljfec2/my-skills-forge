# ADR-001: Agent execution-unit sizing

- **Date**: 2026-11-29
- **Status**: Accepted
- **Deciders**: Maintainer (my-skills-forge)
- **Tags**: agents, sdd, connexto, planning, token-economy

## Context and Problem Statement

When delivering with AI agents (Cursor, Claude Code, Connexto, SDD), work is often split into many small tickets (file/layer slices) or left as one oversized task. Public heuristics disagree: one side divides estimated effort by a fixed token budget (for example ~150k tokens per ticket); the other rejects over-fragmentation because it burns cache, loses global intent, slows coordination, and turns end-to-end validation into a puzzle. This forge needed an explicit rule for how SPEC, tasks, and validation relate—without adopting a universal token formula.

## Decision Drivers

- Preserve product/intent understanding across sessions without re-deriving architecture every ticket
- Keep each execution unit agent-reliable, evidence-backed, and independently reviewable
- Reuse existing forge contracts (SDD phases, Connexto tasks, trivial fallback, judge gate, skill-shape token budgets)
- Treat context window size as capacity, not as proof of correct execution
- Use ai-memory for continuity, not as a substitute for a coherent unit of work

## Considered Options

- **A** — Size tickets by estimated tokens ÷ fixed “smart zone” (e.g. 150k)
- **B** — Prefer largest possible single agent run within the model context window
- **C** — Split by nature of work: floor = coherent end-to-end testable outcome; ceiling = reviewable, reversible, agent-reliable unit; keep global intent in the SPEC (chosen)

## Decision Outcome

Chosen option: **C**.

Do **not** decompose by file, class, function, or raw token estimates alone. Decompose by the smallest set of **execution units** that each:

1. Preserve the approved SPEC’s intent
2. Can be decided without inventing open architecture mid-flight
3. Can be implemented as a vertical, observable behavior path
4. Can be validated with claim-scoped evidence
5. Can be reviewed and reverted without breaking unrelated deliveries

Token estimates may flag risk (“this may exceed a reliable agent run”) but must not mint ticket counts by formula. Prompt/token budgets for **skills** (`references/skill-shape.md`, `context-budget-guard`) remain separate: they govern injectable surface, not product-task slicing.

### Positive Consequences

- SPEC stays the global map; tasks become execution slices, not fragmented understanding
- Aligns Connexto “small vertical slice with a check”, SDD evidence/review, and iterative-sdd’s reviewable corrections
- ai-memory / handoffs cheapen cross-session continuity without blessing oversized or undersized slices

### Negative Consequences

- Planners must judge “nature of work” instead of applying a numeric shortcut
- Large features still need multiple units when architecture forks or review blast radius is too high
- Teams used to layer tickets (controllers → services → repos) must relearn vertical slicing

## Pros and Cons of the Options

### C — Floor/ceiling by nature of work — Chosen

- + Matches SDD AX-07 (SPEC is source of truth) and Connexto task template intent
- + Couples sizing to validation and independent review, not to prompt folklore
- + Scales as models improve without rewriting a token divisor
- - Requires judgment and occasional re-slicing when evidence/review fails

### A — Tokens ÷ smart zone

- + Simple planning heuristic when unsure
- - Confuses context capacity with execution quality
- - Encourages artificial ticket counts and cache/context loss between units
- - Does not guarantee end-to-end testability

### B — Maximize single-run size to the context window

- + Minimizes handoffs when the change is already well-specified
- - Oversized diffs fail review gates and raise blast radius
- - Open architectural decisions inside one run produce unreliable improvisation

## Links

- Operational guide: [../../references/agent-execution-unit.md](../../references/agent-execution-unit.md)
- Skill shape / injectable budgets: [../../references/skill-shape.md](../../references/skill-shape.md)
- SDD workflow: [../../skills/engineering/sdd-workflow/SKILL.md](../../skills/engineering/sdd-workflow/SKILL.md)
- Connexto planning: [../../skills/engineering/connexto-development-workflow/references/planning.md](../../skills/engineering/connexto-development-workflow/references/planning.md)
- Connexto tasks template: [../../skills/engineering/connexto-development-workflow/templates/tasks.md](../../skills/engineering/connexto-development-workflow/templates/tasks.md)
