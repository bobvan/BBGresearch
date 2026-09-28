<!-- SCAFFOLD placed by the lead 2026-09-28 from docs/design/charter-routing-proposal.md (Bob's decisions of 2026-09-25) and CLAUDE.md. Nothing in docs/charter/ is charter until Bob edits and commits it; only Bob merges here. -->

# BBG — standing operational rules

**Owner: Bob.** Directives that shape every action. Goals and framing are in `project.md`. The agent-facing recognition table and coordination protocol stay in CLAUDE.md and `docs/design/agent-coordination.md`; this file holds only what Bob directs.

## RULE 0 — Bob is likely to change his mind as he learns (Bob, 2026-09-28)

If we knew where we'd end up, there'd be nothing to research. Rules below may be softened, changed, or dropped as we learn. Follow them, but not blindly. Suggest changes as you see appropriate to advance project goals. If you're held back from your goals by rules, tell Bob.

## RULE 1 — Arm the pins, then prove it from the RF (Bob, 2026-09-20)

Never write a constant naming a hardware state (`COMB = 32000`) without first running the code that sets the pin. A constant in a script is a claim about hardware, and nothing checks it against the pin unless you make it. (1) Arm via `tools/sdpout.py`. (2) Verify from the RF, not the invocation — arming is not sufficient; use `tools/require_signals.py::require_comb_pps`, which arms and then proves BOTH references in a live capture and fails loudly naming which is absent. Notch dominant carriers first; score grids with a median, never a mean. (3) Log the pin state beside the data — and know that it is DRIVER state: any igb reset, and a PHC clock step (frequency-mode PEROUT), un-arms pins while sysfs still says armed. Both failures are silent in the direction that produces a number. Full text and evidence: CLAUDE.md, RULE 1.

## RULE 2 — Establish every state you depend on, idempotently, at the top (Bob 2026-09-27)

RULE 1 distrusts your own claim about hardware; RULE 2 distrusts the previous user's state — usually you, minutes earlier. Code that cannot run unless the PHC (or a pin, a gain, a branch) is set a certain way starts by SETTING it, not by checking and aborting. They compose: establish (2), then prove (1).

## PHC discipline — frequency-only steering in steady state; one initial step permitted (Bob, 2026-09-12; softened 2026-09-26)

Design A: phase-lock the PHC by frequency-only steering; the injected PPS marks true seconds; never re-arm the comb or step the PHC inside a measurement campaign (the binding test: is anyone retaining raw that contains the comb). ONE initial step is allowed when the PHC is too far off to slew — this is a job chrony/NTP is designed for — and a future bbgld must be able to step when it holds a solid reference and finds the PHC too far to slew. Step FIRST, then arm, then prove. Use ts2phc/phc2sys/chrony or `tm2servo`; do not hand-roll stepping.

## Calibration before survey (Bob)

Get calibration and its LIMITS right first. A survey number taken through an uncharacterised instrument is not a result.

## The record

- Never delete a wrong result: amend in place with a dated correction; retractions are kept and indexed. A record of only the survivors misrepresents how reliable the survivors are.
- Mark confidence: measured / derived / assumed. A number without its conditions is not a result.
- Cite primary sources; cache durable references in doclib rather than committing PDFs.
- Keep the timing and positioning budgets separate.
- Report a measured result once: the measuring agent reports it; the lead reports only what changed in the shared docs.

## Publishing — public by default; the NEVER rows (Bob, 2026-09-20)

The research is meant to be public; privacy protects personal details for Bob and his family and nothing else. The repo is private today for coherence, not secrecy. A private→public flip exposes the ENTIRE history, so a NEVER-row item must never be committed even once:

| category | verdict | basis |
|---|---|---|
| surveyed or derived POSITIONS — including anything they can be inferred from (ranges, bearings, travel times to publicly-located transmitters) | **NEVER** | sourced (PePPAR-Fix excludes them five ways); a deployed site is a private residence — sites by label only (FoB0, FoB1) |
| credentials, tokens, keys | **NEVER** | sourced |
| tailnet names, `*.ts.net`, VPN identifiers | **NEVER** (our rule) | a route into the reachable private network |
| personal details about Bob, family or third parties | **NEVER** | privacy — e.g. a named friend is "a broadcast engineer" |

Fine to publish: hostnames, RFC1918 addresses, `/home/bob` paths, SDP maps, bench topology — settled against PePPAR-Fix's public tree. Vendor NDA material (the i226 strapping/SDP3 notes) is not committable. Scaffolding (`NOTES/`, `tmux-up`) stays out of the repo.
