# Is the committed `CLAUDE.md` safe to publish? — audited, 2026-09-25

**Verdict: yes. Nothing in `CLAUDE.md`'s history — any branch — is on this repo's NEVER list.**
Recorded because it will be asked again at the public flip, and because it was asserted otherwise
in a review proposal and the assertion did not survive measurement.

## Method

`git log --all -p -- CLAUDE.md` piped through a case-insensitive grep for each NEVER-list category
in `CLAUDE.md`'s own publishing section, plus the FINE-list categories for comparison. History, not
just the working tree, because a private→public flip exposes every commit.

## Result

| pattern | hits | what they actually are |
|---|---|---|
| `ts.net` | 7 | **the policy text stating the rule** |
| `tailnet` | 14 | same |
| `secret` | 7 | same |
| `token` | 5 | same |
| `tailscale`, `wireguard`, `password`, `passwd`, `api[_-]?key`, `BEGIN … PRIVATE KEY` | **0** | — |
| RFC1918 addresses (`192.168.`, `10.168.`) | **0** | — |
| coordinate-like `NN.NNNN+` | none found | — |

**Every single hit is the prohibition, not an instance of the prohibited thing.** Inspected
line-by-line: lines 365, 366, 381, 383, 399, 402 of the working-tree file, all inside the
publishing-policy discussion, and a filter for hits *outside* that discussion returns nothing.

What is present: **hostnames ×5** and **`/home/bob` ×1**. Both are explicitly on this repo's FINE
list, which is not a guess — it is calibrated against PePPAR-Fix's already-public tree carrying
**2,237 hostname references, 54 RFC1918 addresses and 222 `/home/bob` paths**. The policy says in
terms that host-specific operational detail can live here, and that the rule is "no positions, no
credentials, and nothing that is a route into the private network."

## The pitfall this exposes, which is the reusable part

**A keyword audit counts the prohibition as an instance of the prohibited thing.** A document that
*states* a rule against tailnet names contains the string "tailnet" more often than a document that
merely obeys it — so the file most careful about a leak scores worst on a grep for it. Any
publish-safety scan of a repo whose policy is written *inside* that repo will do this, and the
failure direction is toward false alarm: it manufactures work, and in this case it was the strongest
stated argument for rewriting the git history of a repo with three live worktrees.

**Rule: a leak audit must inspect its hits, not count them.** The count answers "does this word
appear", and the question is "does an identifier appear".

## Consequence

There is nothing to scrub, so **the answer to "rewrite history or accept and scrub later" is
accept** — a history rewrite would buy no privacy and cost real risk across three worktrees. Re-run
this audit before the public flip rather than trusting this entry, and re-run it over the whole tree
and not just `CLAUDE.md`; the method above is the part worth reusing.
