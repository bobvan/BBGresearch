# Independent mechanical check of the final survey abstract (78b7689, re-run on 20d008e)

**2026-10-01, lead.** *Survey froze the text and asked for an independent pass on the stated grounds that
she had already run her own: "a safeguard that exists and passes is not evidence, and I am checking my own
file with my own tools." Bob had gone for the night, so this was the only independent check the submission
got. **Report-only: nothing was changed.** Read from the committed bytes (`git show 78b7689:…`, 15,653 B),
not from a worktree, and measured with a separate implementation rather than by re-running her tooling.*

## Agreement — all six of her word figures reproduce exactly

| | `wc -w` | hyphen-split | hyphen+slash |
|---|---|---|---|
| whole file | **2478** | **2529** | **2538** |
| body (to *Key innovative steps*) | **2406** | **2451** | **2460** |
| steps block alone | **72** | 78 | 78 |

55 hyphenated tokens, which is what carries `wc` 2478 → 2529. Headings all five, correctly spelled, in
ascending order at L4 / L18 / L138 / L265 / L276 — her line numbers exactly. Geometry: 306 lines, longest
**exactly 72**, none over, no trailing whitespace. Zero non-ASCII.

## What this pass added beyond hers, all clean

Checks chosen because a form paste can fail on things a non-ASCII count does not see: **CRLF 0, tabs 0,
non-breaking spaces 0**, and **zero markdown artifacts** (`**`, backticks, leading `#`, pipes, underscores)
that would paste literally into a plain-text field. Retired terms verified **across parts of speech**, not
just the form they were retired in: **`span|spans|spanned|spanning` = 0**, so her verb-form self-correction
held. Bare "terminator" 0. House rules: no `$25`/`$30`, `$40` present, reference named **SXT-D** with no
stale `GNSSDO`/`M600`. One British-spelling hit, **"characteristics" — a false positive** (identical in both
dialects; the pattern `characteris\w*` catches it).

**And one charter check worth recording as a positive:** the abstract contains **"BBG" 0 times, "broadcast-
backed" 0, " backup" 0.** The separation Bob's charter requires is satisfied *mechanically*, not just
editorially — the text cannot be read as claiming the BBG conjunction because it never names the project.

**Only cosmetic finding:** 32 mid-line double spaces (plus 15 after sentence ends). Harmless — every word
counter splits on whitespace runs — and not worth touching a frozen file for.

## ⚠ The one open question, which is not mechanical

Everything above clears **if** Bob's reading is right that *Key innovative steps* has its own form box and
does not count. **If it counts, the whole file is 29–38 words OVER a hard 2,500 limit** under any
hyphen-splitting counter (2529 / 2538), while clearing on `wc` alone (2478).

**My reading does not differ from his, and there is one piece of positive corroboration:** the form's own
limit sentence — *"should be between 500 and 2,500 words and should describe the objectives, methodology,
anticipated or actual results, conclusions and significance"* — enumerates exactly the five sections the
body contains and **does not mention innovative steps.** That is *consistent with* a separate field. It is
not proof, and the exposure is asymmetric, so:

**The form is the authoritative counter and it is free to read at submission.** If there is one box rather
than two, Survey's measured **Cut A — 53 words of indoor-bootstrap mechanism**, which is squarely inside
KBS's own "save it for the paper" — clears every convention (2538 − 53 = 2485). **Cut B alone (18 words)
does NOT clear** (2520); she told Bob the opposite before measuring and corrected it, and this pass
confirms her correction rather than her first answer.

## ⚠ Re-run 2026-10-02 on the NEW FREEZE, `20d008e` — everything above describes `78b7689`

*Survey moved the file twice after the freeze this record was written against and signalled a new freeze at
`20d008e`. The bytes were read with `git show 20d008e:…` (15,697 B, 308 lines) and measured with a second
separate implementation, which was first required to reproduce every `78b7689` figure above exactly — it did
(2478/2529/2538, 2406/2451/2460, 72/78/78, 55 tokens, longest 72, all zeros) — before being trusted on the new
bytes.* **Report-only; nothing changed.**

**The diff is exactly the two edits she described and nothing else:** `ddeae51` X310 $5,000 → $11,000 (one
paragraph rewrapped, word count unchanged); `20d008e` "dilution of precision" → "DOP, which is set by the angular
spread of the sources alone" (+10 words). `$5,000` now 0, `$11,000` 1, "dilution of precision" 0, `DOP` 1.

| `20d008e` | `wc -w` | hyphen-split | hyphen+slash |
|---|---|---|---|
| whole file | **2488** | **2539** | **2548** |
| body (to *Key innovative steps*) | **2416** | **2461** | **2470** |
| steps block alone | 72 | 78 | 78 |

All three of her figures (2,488 / 2,461 / 2,470) reproduce exactly. Body margin under the worst-case convention is
now **30 words** (was 40). Headings five, spelled and ordered as before, at L4 / L18 / L139 / L266 / L277, with
*Key innovative steps:* at L298. Geometry: 308 lines, longest **exactly 72**, none over, no trailing whitespace.
The four checks she did not re-run — **CRLF 0, tabs 0, NBSP 0, markdown artifacts 0** — and non-ASCII 0 are
unchanged. Retired-term and charter checks unchanged: `span*` 0, "BBG" 0, "broadcast-backed" 0, "backup" 0;
`$40` 1, SXT-D 1, GNSSDO/M600 0.

**The open question is unchanged in kind and 10 words worse in degree.** If *Key innovative steps* counts
against 2,500, the file is now **39–48 words over** on a hyphen-splitting counter (2539 / 2548) while clearing
on `wc` (2488). **Cut A (53 words) still clears every convention — barely: 2548 − 53 = 2495.** Cut B (18) still
does not. The form's counter at paste time remains authoritative.
