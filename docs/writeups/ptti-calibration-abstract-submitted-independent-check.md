# Independent mechanical check of the SUBMITTED calibration abstract (tag `ptti2027-calibration-abstract-submitted-v2`, 2a2e381)

**2026-10-02, lead.** *Caleb sent the freeze signal after Bob submitted the text to ION. This is therefore a check of the
RECORD of what ION has, not a pre-submission gate — report-only, nothing can or should change.* Read from the tagged
bytes (`git show <tag>:docs/writeups/review-copies/ptti-calibration-abstract-draft6-plaintext.txt`, 16,060 B, 297 lines),
measured with the same second implementation used for the survey abstract, which was validated by reproducing every
figure of that file's `78b7689` record before being trusted here.

## The two tags differ by exactly the one word Caleb said

`-submitted` → `-v2`: line 295, `lock's` → `clock's` (key step 3), corrected in the ION portal after the word-level diff
of the first tag caught it. No other byte differs. Both remaining `lock's` substring hits are `clock's` (L178, L295).

## Agreement — Caleb's figures reproduce exactly

| | `wc -w` | hyphen-split | hyphen+slash |
|---|---|---|---|
| whole file | **2528** | 2609 | 2614 |
| body (to *Key innovative steps*) | **2414** | 2490 | 2494 |
| steps block alone | **114** | 119 | 120 |

69 hyphenated tokens. Headings five, correctly spelled, ascending: *Objectives.* L4, *Methodology.* L21, *Results.* L182,
*Conclusions.* L228, *Significance.* L262; *Key innovative steps:* L283. Title (L1–2): *Comb-and-pulse injection for
GNSS-referenced timestamping of over-the-air signals with software-defined radios.* Geometry: 297 lines, longest
**exactly 72**, none over, no trailing whitespace, no mid-line double spaces. **Zero** non-ASCII, CRLF, tabs,
non-breaking spaces, markdown artifacts.

## Vocabulary and charter — all clean

Retired terms absent: `comb slope` 0, `comb intercept` 0, `comb-line fit` 0, `slope alone` 0, `f_beat` 0, bare `eps`/
`epsilon` 0, `terminator` 0, `VLF` 0, `calibrated GNSS time` 0, `true GPS time` 0. The retracted number pair absent:
`131 Hz` 0, `22 Hz` 0. The new vocabulary present and used consistently: *harmonic fit* ×1, *harmonic-fit slope* ×6,
*harmonic-fit intercept* ×3, including the rule itself — "the harmonic-fit intercept is applied only where it is
trustworthy" and "the harmonic-fit slope is applied as the scale correction". **Charter separation satisfied
mechanically: "BBG" 0, "broadcast-backed" 0, " backup" 0.** `$40` ×2, no other price. `span*` = 1 ("settings spanning
36 parts per million") — **not a finding**: that word was retired file-locally in the survey abstract after a reviewer,
not in GLOSSARY or CLAUDE.md, and here it is ordinary English.

## The same open question as the survey abstract, with larger exposure — moot, since it is submitted

If ION's counter treats *Key innovative steps* as part of the 2,500: `wc` 2528 (**+28**), hyphen-splitting 2609–2614
(**+109 to +114**). If it is a separate box, every convention clears (body 2414 / 2490 / 2494). The form accepted the
text, which is the only counter that matters and is now the record; this paragraph exists so that a later reader of
the two files knows the exposure was known and identical in kind to the survey abstract's (which cleared by 5 on the
worst convention, where this one would not have).
