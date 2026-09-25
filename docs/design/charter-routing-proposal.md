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

---

## Bob's decisions — RESOLVED (2026-09-25)
1. **bbg-accuracy-goals → docs/charter/project.md.** (goal)
2. **gnss-failure-classes → project.md, as FRAMING** — how we position our work relative to others.
   By the same principle, **bbg-clock-definition → project.md** (mission framing). "Framing =
   positioning relative to others" is the rule for what belongs in project.md.
3. **Publishing policy → project.md** — but Bob reviews the NEVER rows first (below).
4. **Agent mandates are Bob's** — he changes them, slowly (weeks/months) but they will change. Start
   point: a BRIEF self-draft from each agent (past work + current direction), which Bob then owns/edits.
5. **Charter merges are Bob-only** — the merge responsibility for `docs/charter/` differs from the rest
   of `docs/` (peer consensus); only Bob approves a charter merge, backed by a guard flagging any
   `charter/` diff for him.

## NEVER rows — FOR BOB'S REVIEW (currently in CLAUDE.md's publishing policy; → project.md)
The public-flip exposes ENTIRE history, so a NEVER-row item must never be committed even once. Current
rows (confirm / adjust):

| category | verdict | basis |
|---|---|---|
| surveyed or derived **POSITIONS** | **NEVER** | sourced — excluded 5 ways (`antennas.json`, `antPos.json`, `antPos.json.bak.*`, `*-pos.json`, `state/**/*.{json,toml}`, `data/`); rationale: they locate the residence |
| **credentials, tokens, keys** | **NEVER** | sourced — `ntrip*.conf`, `*.secrets` (with `!ntrip*.conf.example` keeping the shape) |
| **tailnet names, `*.ts.net`, VPN identifiers** | **NEVER (our rule)** | inference, not sourced; a route INTO the reachable private network |
| personal details about Bob / family / third parties | **NEVER** | privacy |

For contrast, the **FINE-to-publish** boundary (settled against PePPAR-Fix's public tree — 2,237
hostnames / 54 RFC1918 / 222 home paths): **hostnames, RFC1918 IPs, `/home/bob` paths, and
host-specific operational detail (SDP maps, bench topology) are all publishable.** Only the NEVER rows
above are withheld. (Verified this session: the committed CLAUDE.md history contains none of the NEVER
categories — only the policy text describing them.)

## Agent-mandate seeds (brief self-drafts → docs/charter/agents/<name>.md; Bob owns thereafter)

### bbgresearch (lead) — draft
I hold the research direction and charter for using terrestrial broadcast transmitters to back up GNSS
for timing (PNT). **Past work:** set the project framing (BBG clock definition, gen-1 accuracy goals,
prior-art positioning); ran the PHC/servo/KF timing chain and the comb+PPS "timing watermark"; authored
the PTTI abstract and the formal bottom-up calibration protocol; and coordinated the hive — the
agent-coordination conventions, the change-notice protocol, default radio-holder at the bench, and the
current memory/knowledge-architecture cleanup. **Current direction:** keep the work pointed at gen-1
(10 ns over PTP, TCXO adequate); drive calibration-before-survey with Caleb and the timing/
common-reference ledger with Survey; land the PTTI paper; and steward the knowledge architecture
(charter + lean recalled memory + governed docs).

### caleb — (awaiting Caleb's self-draft)
### survey — (awaiting Survey's self-draft)
