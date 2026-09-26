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

---

# The whole repo, whole history — done 2026-09-25

> ## ⚠ VERDICT NARROWED 2026-09-26 — the stated bound fired, and it fired the same week
>
> The verdict below said *"nothing on the NEVER list is anywhere in this repo's history."* **That is
> too strong and is narrowed here.** What the scan actually established stands unchanged: no
> coordinates, no credentials, no tailnet identifiers, and every keyword hit is the policy text
> stating the rule.
>
> **But the NEVER row is about POSITIONS, not about coordinates**, and on 2026-09-26 an audit
> prompted by the new site-labelling scheme found a **derivable** position in committed docs: several
> measured *ranges* to individually named, publicly-located transmitters (FCC/FAA data gives their
> coordinates), each of which is a circle, plus one angular separation that is a range statement in
> disguise. Two such circles intersect in two points and a third selects one. **A set of ranges is a
> position even though no coordinate appears anywhere.** Removed from HEAD in the same pass; the
> technical claims each range supported were preserved, because in every case the operative datum was
> a signal level or an operational conclusion and the distance was incidental to it.
>
> **The scan was not wrong; its bound was load-bearing and correct.** Bound 2 below says in terms
> that the method *"catches coordinates in the forms we store them in"* and **"would not catch a
> position written out in words, or a landmark description that locates by inference rather than by
> number."** That is exactly the class that was found. So the lesson is not that the audit failed —
> it is that **a bound written on a negative is what makes the negative safe to act on**, and an
> unqualified "clean" would have been read as covering this.
>
> ⚠ **What this means for the flip is Bob's call, not an agent's.** These are in history, and
> `CLAUDE.md` has already decided *accept rather than rewrite* on the general question — but that
> decision was taken when the believed answer was "nothing to scrub", and this is an instance rather
> than a prohibition. **Surfaced to Bob explicitly.**
>
> **And the method needs a third pass that neither of the two below is:** a *semantic* review for
> locating-by-inference — ranges, bearings, landmark and travel-time descriptions, angular
> separations between known points. No regex finds these; a reader asking *"could someone
> triangulate from this?"* does.

**Verdict, as originally written and now narrowed by the block above: nothing on the NEVER list is
anywhere in this repo's history. The flip is safe on that
axis.** This closes the scope gap the section above asks for in its own last sentence: that audit's
method line is `git log --all -p -- CLAUDE.md`, so it verified one file thoroughly and **the repo had
never been scanned.** Anyone reading "audited, verdict yes" at the flip would reasonably assume more
coverage than existed.

## Method

Two passes over **719 commits on every ref**, because the two question shapes need different tools:

* **Fixed strings → `git log --all -S<string>`.** The pickaxe answers "did this ever appear in any
  commit", which is the right question for a literal identifier.
* **Patterns → `git log --all -p` filtered to added lines.** Needed for coordinates and RFC1918,
  which are shapes rather than strings.

## Result

| category | commits | what the hits actually are |
|---|---|---|
| `.ts.net` | 3 | `CLAUDE.md`, `charter-routing-proposal.md` — **the policy text stating the rule** |
| `tailscale` | 1 | this audit page itself |
| `antPos`, `antennas.json` | 5 | policy text citing PePPAR-Fix's exclusions |
| `BEGIN RSA/OPENSSH PRIVATE KEY`, `api_key`, `password`, `secret`, `bearer` | **0, ever** | — |
| **paired decimal coordinates** | **0, ever** | every match is frequencies, phase values or KiCad board coordinates |
| `latitude` / `longitude` / `ecef` keys | 2 | prose about arcsecond rounding; a KiCad UUID beginning with the hex `ecef` |
| RFC1918 addresses | present | USRP `192.168.10.2/.3`, CloudIQ `10.168.60.1` — **on the FINE list**, and the calibration is PePPAR-Fix's public 54 |

**The pitfall from the section above reproduced exactly at repo scale**: every tailnet and position
hit is the prohibition rather than an instance, and the three files that score worst are the three
files *about* the policy. Inspected, not counted.

## ⚠ Two bounds on this negative, because a privacy scan's dangerous failure is the FALSE one

1. **Reachability.** It covers commits reachable from current refs. That includes the deleted
   `survey` branch, since it was merged to `main` first. Unreachable local objects are never pushed,
   so a flip cannot expose them — but **a branch deleted *without* merging would leave work this
   scan does not see and a flip does not publish.** Both halves matter: it is out of scope *because*
   it is out of reach.
2. **Pattern-shaped, not semantic.** It catches coordinates in the forms we store them in. **It
   would not catch a position written out in words**, or a landmark description that locates by
   inference rather than by number. No such thing was found in the reading done for this pass, but
   that is a weaker statement than the table above.

⚠ **And an anchoring lesson from running it.** An unanchored coordinate pattern matched the words
*longer*, *accumulates* and *alone*. Those were harmless false positives, but a loose privacy grep's
**dangerous** failure is the opposite one — a real identifier missed because the pattern drifted —
and a scan that produces noisy hits invites relaxing it further. **Anchor the pattern, or run a
second independent scanner; do not tune a privacy grep for a quiet output.** Both were done here: the
scan was run independently of the lead's, which is the point — two scans catch what one shared blind
spot cannot.
