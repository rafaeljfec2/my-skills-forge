# Agent artifact contract

Decision records: [ADR-002](../docs/adr/ADR-002-short-durable-artifacts.md), [ADR-001](../docs/adr/ADR-001-agent-execution-unit-sizing.md). Execution sizing: [agent-execution-unit.md](agent-execution-unit.md).

Load this reference when planning or reviewing agent work. **Do not** paste it into chat replies or `SKILL.md` bodies.

## Durable vs scaffolding

| Class | Contents | Lifetime | Forge homes |
|---|---|---|---|
| **Durable** | Behavior, out-of-scope/constraints, full Evidence block (incl. Budget) | Tests, PR, ADR, ai-memory | SDD SPEC; Connexto `spec.md` + AC in `plan.md` |
| **Scaffolding** | Blast-radius file list, decision notes, task checkboxes, phase tags at gates | Archive after DONE | Intake output; `plan.md` / `tasks.md`; tagged handoffs |
| **Process** | State machine, judge spawn, validate commands | While run active | Connexto `.connexto/`; SDD phases |

## Minimum durable template

```markdown
## Behavior
<observable outcome after the change>

## Out of scope
<what this unit will not change; non-inferable rules>

## Evidence
- **Claim:** …
- **Success type:** test|build|lint|command|manual|oracle
- **Evidence path:** …
- **Budget:** minimum check(s) that establish the claim
- **Affordance?:** only if truth is not directly observable today
```

Trivial deliveries may use the 1–2 line evidence form in [trivial-fallback.md](../skills/engineering/sdd-workflow/references/trivial-fallback.md).

## Forbidden in the durable artifact

- File-by-file or layer-by-layer implementation playbooks
- Ticket lists that mirror controllers / services / repositories
- Token÷N formulas for ticket counts
- Duplicating what the agent will plan inside the implementation loop

**Allowed in scaffolding:** Intake blast-radius file list (for AX-08), not as execution tickets.

## Frozen Connexto headings (engine)

Do not remove these while `transition_ops.py` is unchanged:

- `spec.md`: `## Behavior`
- `plan.md`: `## Acceptance criteria`
- `tasks.md`: at least one `- [ ]`

Logical “one contract”; physical files remain separate.

## Flow

```text
Short durable intent
  → agent explores + plans internally
  → implement (TDD when applicable)
  → claim-scoped evidence
  → senior-code-review-judge (Phase 7 / Connexto REVIEW)
```

ai-memory carries continuity across sessions; it does **not** replace written acceptance criteria or tests.

## When to expand

Expand beyond the minimum template when **DEEPWORK=yes** ([evidence-and-loop.md](../skills/engineering/sdd-workflow/references/evidence-and-loop.md) brake), multiple independent delivery boundaries, or auth/money/data surfaces require extra constraints. Still avoid implementation tutorials in the durable doc.

## Docs / config trivial predicate

Authoritative rules live in [trivial-fallback.md](../skills/engineering/sdd-workflow/references/trivial-fallback.md) (**Docs-config predicate**). When that predicate matches, use the trivial phase map (omits SPEC + spec-review) instead of the full docs-only pipeline in `pipeline-phases.md`. On doubt → full pipeline.

## Campaign sprint example (parser-compatible)

Sprint plan must list **exactly** `T1`–`T4` labels (`campaign_parse.py`). Value tasks pass [ADR-001](../docs/adr/ADR-001-agent-execution-unit-sizing.md) sizing checks. Queue fillers without behavior are explicit:

```markdown
### Sprint 1 — …
- [ ] T1 — Deploy webhook accepts signed payload (vertical slice + integration test)
- [ ] T2 — queue filler / no behavior — reserves campaign slot until FEAT-002 is scheduled
- [ ] T3 — queue filler / no behavior
- [ ] T4 — queue filler / no behavior
```

Do not invent four behaviors solely to fill slots.