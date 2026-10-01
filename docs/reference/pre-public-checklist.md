# Before the private → public flip — the standing checklist

**Created 2026-10-01.** The repo is private today **for coherence, not privacy** (CLAUDE.md, publishing
policy), and the flip is an editorial decision Bob makes when the record is ready. ⚠ **A flip exposes the
ENTIRE history**, so anything in a NEVER row must never have been committed even once — which makes some
of these items history checks rather than tree checks.

**Maintenance rule, the same one the pending-decisions list carries:** when an item is done, mark it here
in the same action. A pre-flip list that no longer describes what is pending is worse than none, because
it is consulted at exactly the moment nobody has time to re-derive it.

## Editorial

| # | item | why | state |
|---|---|---|---|
| 1 | **Sweep the repo to American spelling** — prose only | Bob's stated preference (`~/.claude/CLAUDE.md`, 2026-10-01). Measured 2026-10-01: **~449 occurrences across 165 files**, mostly `characterisation`, `analyse`, `organise`, `centre`, `metre`, `artefact`, `modelling`. Deferred deliberately: a 165-file diff collides with in-flight work by other agents, and some instances sit in **tool names, function names and selftest strings** (`uhfcombfold` docstrings, `combcell_series`) where a blind rename breaks a test or a cross-reference. **Do it as one sweep at a quiet moment, leave identifiers alone, run the selftests after.** The two PTTI abstracts were done immediately (c8124f0) because they ship first | **OPEN** |
| 2 | Decide how external contributors are named | AB is to be acknowledged for the abstract review (`ptti-survey-paper-notes.md` §6) — ask first how they want to be named and whether an affiliation appears, and ask **before** submission. If coauthorship is agreed, that changes bylines, not this list | OPEN — Bob |

## Privacy — tree AND history

| # | item | why | state |
|---|---|---|---|
| 3 | **Re-run the whole-tree, whole-history privacy audit** | `claude-md-publishing-audit.md` says so in its own words: re-run the audit before the flip rather than trusting its entry, and over the whole tree rather than `CLAUDE.md` alone. Commits land daily, so the 2026-09-25 result is a snapshot, not a guarantee | OPEN |
| 4 | **The DPA-locating distance in history** | `pending-decisions-for-bob.md` #5. The phrase is gone from the tree (`ae6c14b`) but remains in every earlier commit, and the flip exposes history. An accepted exposure recorded as accepted is fine; an unnoticed one is not — either answer wants a line in the audit page | OPEN — Bob's call |
| 5 | **Re-verify no SSIDs or PSKs** | Checked clean 2026-10-01 (neither SSID nor NetworkManager profile name appears in the tree or in any commit in history), but NewHat's WiFi profiles name Bob's family and a third party's household, and either locates a residence. Re-check at flip time | checked 2026-10-01, **re-check at flip** |
| 6 | **Re-verify no vendor-NDA material** | `i226-strapping-and-sdp3` (Intel CNDA) is not committable. Confirm it never landed, in tree or history | OPEN |
| 7 | **Third parties stay de-identified** | the broadcast engineer is "a broadcast engineer" in anything committed and his location never appears; FoB sites by label only, never address, coordinates, or a distance that locates them | standing rule — verify |
| 8 | **Scaffolding still excluded** | `NOTES/`, `tmux-up` are excluded via `.git/info/exclude`, which lives in the **common dir** and therefore governs all three worktrees — the `correct-end-state-dangerous-interval` lesson is about exactly this file. Confirm the exclusions are intact and that nothing slipped in while they were edited | OPEN |

## Coherence (the actual reason it is private)

| # | item | why | state |
|---|---|---|---|
| 9 | Retraction index complete | `docs/measurements/README.md` indexes retractions; a reader's trust in the survivors depends on the overturned results being visible. Several landed in the last week | verify |
| 10 | No dangling pointers after the CLAUDE.md thinning | `pending-decisions-for-bob.md` #1 un-tracks and thins `CLAUDE.md`; several pages point into it (`RULE 1` full text, the recognition table). Those pointers must resolve after the move | OPEN — depends on #1 |
