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
| 7 | **Third parties stay de-identified** | the broadcast engineer who reviewed our work is "a broadcast engineer" in anything committed (⚠ an earlier version of THIS row named him, so his first name is in history: item 12) and his location never appears; FoB sites by label only, never address, coordinates, or a distance that locates them | standing rule — verify |
| 8 | **Scaffolding still excluded** | `NOTES/`, `tmux-up` are excluded via `.git/info/exclude`, which lives in the **common dir** and therefore governs all three worktrees — the `correct-end-state-dangerous-interval` lesson is about exactly this file. Confirm the exclusions are intact and that nothing slipped in while they were edited | OPEN |

## Coherence (the actual reason it is private)

| # | item | why | state |
|---|---|---|---|
| 9 | Retraction index complete | `docs/measurements/README.md` indexes retractions; a reader's trust in the survivors depends on the overturned results being visible. Several landed in the last week | verify |
| 10 | No dangling pointers after the CLAUDE.md thinning | `pending-decisions-for-bob.md` #1 un-tracks and thins `CLAUDE.md`; several pages point into it (`RULE 1` full text, the recognition table). Those pointers must resolve after the move | OPEN — depends on #1 |

## Found by the 2026-10-28 whole-history scan (the lead)

Bob, 2026-10-28: **flip public no later than the Dec 1 paper submission**, so peer reviewers can see the repo if they
want. The scan read **every unique blob reachable from any ref** (2,900 blobs, 2,015 commits, 162 branches), not just the
tree. It used two scripts that mask what they find, so the reports are safe to keep: `histscan.py` and `histscan2.py`,
to be committed as a tool (item 13).

**Clean, all history [M]:**
- no tailnet names or `*.ts.net`, and no Tailscale (100.64/10) addresses;
- no private keys, no tokens (GitHub, OpenAI, AWS, Slack forms), and no password values (the hits were variable names
  and the caster-password *paths*, which is the intended pattern);
- no decimal Chicagoland coordinates, no ECEF triples, no street addresses;
- no site-to-tower distance-plus-bearing pairs;
- no blob over 5 MB.

The only degree-minute coordinates are a **public transmitter's** (Willis Tower, `chicago-transmitter-sites.md`). The
"family" hits are sentences saying the Wi-Fi profiles *name* family members, without naming anyone.

| # | item | why | state |
|---|---|---|---|
| 11 | **GPS EXIF in a FoB1 photo — in HISTORY** | `docs/images/2026-10-02-newhat-fob1-clock.jpeg` carried a **13-tag GPS block** (iPhone 17 Pro, 2026-10-01 09:22), i.e. a private residence's position, from 863d5cb onward, on main and 20+ branches. The "strip EXIF before commit" rule failed silently: nothing checks it | tree FIXED 8b895e1 (EXIF+XMP dropped losslessly, pixels bit-identical); **history needs the rewrite (item 16)** |
| 12 | **A third party's first name in history** | it was in item 7 of this page from ba2e1a2 (2026-10-01), the one file and commit it appears in | tree FIXED (this edit); **history: item 16** |
| 13 | **Nothing mechanical guards the NEVER rows** | `.gitignore` carries none of the position/credential patterns CLAUDE.md lists, and no hook or check reads images for EXIF. Add the patterns, commit the two scanners as `tools/prepublic_scan.py`, and run it as a pre-commit hook on every worktree | OPEN — the lead |
| 14 | **Branch hygiene** | 162 branches, **156 already merged** into main. Every ref goes public, and a reader can't tell a dead branch from a live one. Delete the merged ones on origin and hub; keep the 7 unmerged, or decide each | OPEN — the lead, with branch leads |
| 15 | **README states the retired framing** | it opens "Can terrestrial broadcast transmitters **backup** GNSS?", while charter v1.0 says BBG is NOT a GNSS backup (GLOSSARY *BBG*). The public's first sentence should be the charter's | OPEN — Bob's words |
| 16 | **History rewrite (one, covering 4, 11 and 12)** | `git filter-repo` on a fresh mirror: replace the GPS photo's old blob with the stripped one, and `--replace-text` the third party's name and the DPA-locating phrase (item 4), across ALL refs. ⚠ It changes **every commit hash**; ~171 seven-hex tokens in `docs/` cite commits, and filter-repo's `commit-map` lets one script rewrite them. Then force-push origin and hub, and all four worktrees re-sync in one quiet window. The alternative, a fresh repo from a snapshot, loses the history that makes the retractions auditable, so I don't recommend it | **Bob's call** |
| 17 | **LICENSE present** | BSD 3-Clause, © 2026 Bob Van Valzah (9485f2b). It covers code; docs and figures may want CC-BY 4.0 alongside | Bob's call |
| 18 | **Locating GEOMETRY from a site (Survey's find, 2026-10-28)** | My first scan required a distance AND a bearing together, and missed **bearings alone**. rules.md's NEVER row includes "ranges, bearings, travel times to publicly-located transmitters": any three bearings from a site to towers with public FCC coordinates triangulate it. ⚠ **Severity (Survey): REGION, not address.** The 08-31 azimuths were computed from a *stand-in* north-west suburban point, not the site, and the ~30 km and ~130 km ranges are metro-scale; but the stand-in was chosen near the site, so redact anyway. A wider scan (`histscan3.py`: a degree figure or km/mi within ~60 chars of a site label, an aim word or a named place, all history, digits masked in its report) flags 24 paths. Sorted by hand, the **LOCATING** passages are: the per-site azimuths to 10 named towns and the "~30 km" path in `2026-08-31-chicago-tv-survey-stability-geometry.md`; "Plano … TV site at N°" in `carrier-viability-ledger.md`; "DPA … N km from the site" in `tools/vor_comb_check.py` and `tools/vor_long.py` (item 4's distance: **already out of the tree since ae6c14b, history only**); "WDMW-LD Milwaukee (~N km)" in `2026-10-11-rf24-reference-switches-between-two-states.md`. **HARMLESS** (kept): azimuth spreads, "2–3° apart", HDOP ceilings, phases in degrees, °C, echo path DIFFERENCES, a transmitter's nominal coverage, WWVB at ~1,450 km. **For Bob:** the nearest airport weather station is named in 10 places (KDPA). That's region-level, not a distance; his call. FoB1 pages need the same check, and antenna-aim records ("re-aimed toward <town>") are the same leak in miniature | tree: **3 passages still live on main, all in Survey's pages** (she redacts); re-scan (the scanner now labels CONTENT in main's tree, not a path that exists there; its first label was wrong); history: item 16's replace-text list (kept in `NOTES/`, never committed, because it holds the bearings) |
| 19 | **Commit author e-mail** (Caleb's flag) | all ~2,021 commits carry Bob's personal address. Precedent: PePPAR-Fix's PUBLIC history already carries the same address in ~1,900 commits, so it is already published. A noreply mapping (`filter-repo --mailmap`) would cost nothing in the item-16 pass | **Bob's call** |
| 20 | **Unmerged work that main already cites** | `papers/calibration-writeup` has 20 commits (10-09..10-11) with pages main cites, e.g. `2026-10-09-ch19-shift-is-not-tuner-group-delay.md`, cited by CLAUDE.md (a dangling citation today). `docs/run6` (Survey) has 3. Merge both BEFORE the window, resolving by reading, with selftests | Caleb, Survey (lead reviews) |

### Plan to Dec 1 (dates are targets; CST6CDT)
| when | what | who |
|---|---|---|
| by Nov 6 | items 13 (scanner + hook) and 14 (branch prune); re-run the scan; item 3 audit re-run | the lead |
| by Nov 13 | item 1 spelling sweep (identifiers left alone, selftests after); items 9 and 10; item 15 README text | the lead, Bob (README) |
| Nov 20 | both paper drafts in (they keep committing; the rewrite comes AFTER) | Caleb, Survey |
| **Nov 23–24 (quiet window)** | item 16 rewrite: freeze all worktrees, mirror, filter-repo, verify by re-scan (expect zero hits), commit-map the doc citations, force-push, re-clone or reset each worktree, re-run all selftests | the lead, with every agent paused |
| Nov 25 | items 5, 6 and 8 re-verified on the rewritten history; final scan | the lead |
| **Nov 26–30** | **Bob flips the repo public**; papers cite the public URL | Bob |
