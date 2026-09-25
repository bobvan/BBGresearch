# Charter routing — proposal for Bob's review

**Status: PROPOSAL, Bob-gated.** This names what would move into the governed `docs/charter/`
layer (Bob-owned: agents *propose* via branch+review, but only Bob approves a `charter/` merge;
`git diff docs/charter/` answers "did the goalposts move?"). Nothing here is executed until Bob
approves. Part of the memory-cleanup disposition + meta's knowledge-architecture proposal (§5).

## Why a charter layer at all
Goals and standing directions are a different *kind* of artifact from findings: directive, rare-change,
and traceable to Bob — not descriptive and agent-authored. Everywhere else in `docs/` agents merge on
peer consensus; under `docs/charter/` only Bob approves the merge. Sweeping a Bob directive into ordinary
`docs/` with the findings would quietly make it agent-editable — the single thing this layer prevents.

## A. Memory files proposed → charter (from the cleanup)
| file | the directive it carries | proposed landing | note |
|---|---|---|---|
| arm-sdps-before-every-run | RULE 1: arm SDP0/SDP1 via `sdpout.py`, then PROVE from the RF, fail loudly if absent | docs/charter/ (RULE 1) | the recall *tripwire* copy (require-signals-armed-and-proved) STAYS in the memory index; only the DIRECTIVE text is charter |
| dont-hand-roll-phc-discipline | use ts2phc/phc2sys/chrony; never own stepping | docs/charter/ | Bob's direction |
| calibration-before-survey | get calibration AND ITS LIMITS right before surveying | docs/charter/ | Bob's stated priority |
| bbg-accuracy-goals | gen-1 targets 10 ns over PTP; TCXO adequate, not the constraint | docs/charter/project.md | **DECIDE: charter (a goal) or docs/design (a finding)? I lean charter.** |
| bbg-clock-definition | a BBG clock always delivers calibrated GNSS time; sky-view and contributing are independent properties | docs/charter/project.md | **DECIDE: charter (mission) or docs? I lean charter.** |
| gnss-failure-classes (already a docs/design page, Survey) | local-vs-systemic denial; a dispersed GNSS-referenced network is an ASSET for local denial, a liability only metro-wide | docs/charter/ | **DECIDE: Survey flagged it charter (directive framing); confirm the move.** |

## B. CLAUDE.md directive sections that also become charter (the untrack half, meta §5–6)
When CLAUDE.md is un-tracked and thinned, its DIRECTIVE content is what moves to charter (the recognition
table + coordination protocol stay as agent-facing material, not charter). Directive sections:
- RULE 1 (arm-the-pins-then-prove) — full text
- "What BBG is" project framing + the two independent properties
- the accuracy-goals table (10 ns / TCXO; White Rabbit gen-2)
- the PHC phase-lock-vs-syntonize DECISION (design A)
- the working rules (research-not-operations, never-delete-a-wrong-result, mark-confidence, cite-primary-sources, distinguish-timing-from-positioning)
- the publishing policy (public-by-default; the NEVER rows) — arguably the most load-bearing directive
**DECIDE: confirm this set, and whether the publishing policy is charter or its own governed doc.**

## Proposed docs/charter/ structure (meta §5)
```
docs/charter/
  project.md        # mission, success criteria (10 ns), scope + non-goals, the real-world anchors
  agents/
    bbgresearch.md  # lead: research direction, coordination, PHC/servo/KF, hold the bench
    caleb.md        # SDR calibration — scope + boundaries
    survey.md       # opportunistic signal survey — scope + boundaries
```
Each agent's (thin, untracked) CLAUDE.md points FIRST at `docs/charter/project.md`, then its own
`agents/<name>.md` — shared big picture, then focus. The agent *mandates* (the three files under
`agents/`) are today's per-agent remit text in CLAUDE.md; **DECIDE: are the mandates Bob-governed too,
or agent-authored under your project.md?**

## Decisions I need from you
1. bbg-accuracy-goals and bbg-clock-definition: charter or docs? (I lean charter — they're goal/mission.)
2. gnss-failure-classes: confirm the move from docs/design → charter.
3. The CLAUDE.md directive set in §B — confirmed? And is the publishing policy charter or a separate governed doc?
4. Are the three agent *mandates* Bob-governed, or agent-authored under your project.md?
5. The governance mechanism — is "only Bob merges anything under docs/charter/" the rule you want, backed by a CODEOWNERS-style guard that flags any `charter/` diff for you?
