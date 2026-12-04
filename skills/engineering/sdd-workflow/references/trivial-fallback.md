# Optional — Trivial Fallback

This baseline allows projects to opt into a Trivial Fallback for genuinely small changes. **A project may disable or override this in its local rule.** If no local rule says otherwise, the fallback below applies.

## Trivial qualification (ALL must be true)

- Touches AT MOST 1 **source** file **OR** qualifies for the **docs-config predicate** below
- No public-behavior change (API, HTTP contract, user-visible render, DB schema, queue event, structured log format)
- No NEW dependency. Patch-bump of an existing dep counts as trivial; minor/major bump does NOT
- No DB migration (even additive)
- No change in a module classified as CRITICAL by the local rule

### Docs-config predicate (alternative file limit)

Use instead of the single-file limit when **all** of the following hold:

- At most **3** touched non-generated files
- Every touched file is documentation (`*.md`, comment-only edits) or non-behavior configuration (no runtime logic, no public contract change)
- No public-behavior change (same rule as above)
- All other bullets in this section still apply

When this predicate matches, treat the change as trivial (Phases 2–3 omitted per table below) instead of the full docs-only pipeline in [pipeline-phases.md](pipeline-phases.md). **Canonical definition** for agents: this section — [agent-artifact-contract.md](../../../../references/agent-artifact-contract.md) summarizes only.

## Examples that qualify

- Three forge `*.md` edits (e.g. README + ADR index + one reference) with no behavior or public API change — docs-config predicate
- Typo fix in UI string literal or comment (1 file)
- Trivial config constant tweak (e.g., timeout 5s → 10s)
- Patch bump of existing dep with no published API change
- JSDoc / non-obvious-intent comment adjustment
- Manual import reordering / formatting

## Evidence path (trivial form)

Replace the full Evidence block with **1–2 lines**, e.g.:

`Claim: <one sentence>. Success type: test|lint|manual. Path: <smoke/focused check>.`

Still hand this mini-block to Phase 7 with the judge package
([evidence-and-loop.md](evidence-and-loop.md), [reviewer-protocol.md](reviewer-protocol.md)).

## Phase map for trivials

| Phase                     | Trivial?            | Detail                                                                                                                                                         |
| ------------------------- | ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Intake                 | MANDATORY           | 1-line classification + affected file                                                                                                                          |
| 2. SPEC                   | OMITTED             | Replaced by short description (1–2 lines) in PR/commit **plus** the 1–2 line evidence form above                                                                  |
| 3. Spec review            | OMITTED             | No separate SPEC, so no spec-review subagent                                                                                                                                 |
| 4. Design                 | MANDATORY (reduced) | Identify file + pointed change (1-3 lines explaining "what" and "why")                                                                                         |
| 5. Test                   | MANDATORY           | Smoke test or focused test covering the change. AX-02 applies (test sacred)                                                                                    |
| 6. Implementation (Green) | MANDATORY           | Minimum code + Claim-scoped evidence + local quality gates                                                                                                     |
| 7. PR + Reviewer          | MANDATORY (reduced) | Full quality gates + `senior-code-review-judge` with **minimum handoff package**. Max **1 round** (if NEEDS_FIX persists = it wasn't trivial — escalate to full pipeline) |

Trivial fallback **reduces review rounds**; it does **not** eliminate Phase 7
Step 3 / the judge. Omitting Step 3 is never a trivial optimization (HR-20,
LIM-11).

## Always enforced (even in trivials)

- HR-01..06, HR-20 + any local HRs
- LIM-01..11
- AX-02 (test sacred), AX-04 (no any), AX-05 (review required via Step 3 subagent), AX-08 (verify)
- Quality gates (ALL)

## When in doubt about triviality

Treat as NON-trivial and follow the full pipeline. The reviewer can reclassify as trivial if it judges the full pipeline excessive.
