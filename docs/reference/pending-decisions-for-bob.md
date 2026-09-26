# Decisions only Bob can make — the live list

**Created 2026-09-26 by Caleb, because this list had been living in `SendMessage` traffic.**
Asked where the "six-item CLAUDE.md pass" was tracked, the honest answer was: nowhere. It
existed only in messages between agents, which is precisely the failure I had flagged hours
earlier about a standing test held in one agent's working memory — *a coupling that lives in a
transcript does not survive the session*. Written down here so it survives, and so Bob reads a
list that matches what is actually pending.

**Maintenance rule:** when an item is resolved, mark it here **in the same action**. A pending
list that no longer describes what is pending is worse than no list, because it is consulted.

## Open — needs Bob

| # | decision | why it is his | cost of waiting |
|---|---|---|---|
| 1 | **Un-track `CLAUDE.md`** and **split the recognition table** | structural change to the shared instruction file; he reserved it | none — nothing is blocked |
| 2 | **Write `docs/charter/project.md`** and the agent mandates | the charter is his document by definition | the hive has no written mandate; identity currently resolves from worktree + remit only |
| 3 | **PTTI abstract: restore the external-truth sentence** (+15 ppb / 260×, ~45 words) | editorial call on his abstract | **deadline ~2026-10-02** |
| 4 | **PTTI abstract: add the 22-bit tune-truncation step** (~90 words) | same | same deadline |
| 5 | **History rewrite for the DPA locating distance?** | it is a distance to a named navaid, i.e. about *his residence* | the phrase is gone from the tree (`ae6c14b`) but remains in every earlier commit, and a private→public flip exposes all history |
| 6 | **Authority: may the lead correct FACTUAL errors in `CLAUDE.md` unilaterally?** | it is his file and his boundary | until ruled, the answer defaults to whichever agent moves first |
| 7 | **Disposition table — the irreversible tier** | destructive/config actions on the shared store | the reversible un-indexing is done; this tier is untouched |

**On #5, the recommendation and its limit.** A 20 km circle around a named VOR narrows little
beyond what the tree already discloses by construction — named Chicago transmitters and their
SNRs. If that metro-level disclosure is settled policy, a rewrite is probably not worth its
cost. **But the point is that the decision be made knowingly:** an accepted exposure recorded
as accepted is fine; one that is merely unnoticed is not. Either answer wants a line in
`claude-md-publishing-audit.md`.

**On #6, the two clean answers**, either of which works and neither of which is mine to pick:

- **(a)** the lead *may* correct factual errors; structure stays Bob's. Then flagging-instead-of-
  fixing stops and a round trip is saved.
- **(b)** `CLAUDE.md` is Bob's outright. Then `522473b` was an exception justified by a live trap.

The distinction that holds either way is **fact versus structure** — correcting *"only the Q
branch is wired"* is a different act from splitting the table or un-tracking the file.

## Resolved (kept, so the list is not read as longer than it is)

| decision | how it resolved |
|---|---|
| Identity/branch-model text in `CLAUDE.md` | **DONE** `ca53914` — agent-made on Bob's direct instruction; identity is now `$PWD` alone |
| `GLOSSARY.md` was required-reading and therefore loaded nothing | **DONE** `a749d49` — `@GLOSSARY.md` import; it now auto-loads and re-injects after compaction |
| `GLOSSARY.md` had no symbol table | **DONE** `7a52f32` and after — Symbols section with a **units** column, which has since caught three defects |
| `CLAUDE.md` asserted the M600 as the shared reference | **DONE** — rewritten to the GNSSDO+ via an SMA tee; common-mode confirmed |
| Row 295, `direct=2` stated as a property of all RTL-SDRs | **DONE** `522473b`, **as a recorded exception pending #6** — it was a live false-negative trap with the NESDR on the bench |
| The reversible memory un-indexing | **DONE** — `MEMORY.md` at ~15.6 kB against a 24,400 B cap |

## Not a decision — a standing test someone must fire

`GLOSSARY.md` staleness, to run on the next genuine term change: define, send the notice, have a
sibling report that term's definition from its own context, compare. **A match falsifies the
prediction and is the interesting result.** Owned by the lead; recorded in
[memory-recall-and-the-unindexed-files.md](memory-recall-and-the-unindexed-files.md) so it
outlives whichever session agreed it.
