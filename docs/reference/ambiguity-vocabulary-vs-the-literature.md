# Our ambiguity vocabulary against the literature — what is standard, what collides, what is ours

**Date:** 2026-10-01 · **Confidence:** derived (literature search, primary sources cited; two
items flagged as attested-but-not-full-text-verified) · **Prompted by:** reviewer KBS asking
"what's a span?" and "ladder??" on the PTTI survey abstract draft 2.

**Why this page exists.** The abstract carries the *conclusions* of this check in a single
defining passage. The *evidence* — who uses which word, with what meaning, and where — is what
the paper will need, and it would otherwise live only in a transcript. Settled here so the
question is not re-opened in two months.

## Verdicts

| our term | verdict | consequence |
|---|---|---|
| **ladder** | **our coinage** — the concept is thoroughly standard under four other names; the *word* is used for it nowhere | **kept**, anchored to the standard names on first use |
| **span** (= log10(cell/resolution)) | **standard with a DIFFERENT meaning — the dangerous case** | **renamed to "dynamic range"** |
| **cell** (= the ambiguity interval) | **INVERTS radar usage** | defused by writing "the ambiguity interval of…" in the metric definition; full rename deferred |

## 1 · "Ladder" — the concept is standard, the word is not

A search for `"ambiguity ladder"`, `"ladder of ambiguities"`, `"ladder of wavelengths"` returns
nothing in GNSS, radio navigation, VLBI or optical ranging. Four communities have their own
settled name for *resolving a coarse observable to fix the integer of a finer one*:

| community | their term | note |
|---|---|---|
| **GNSS** | **cascade** — Cascading/Cascade Integer Resolution (CIR), and **TCAR** (three-carrier ambiguity resolution) | ION-native, so the best word to borrow for an ION venue. Jung, Enge & Pervan, ION GPS 2000. ⚠ CIR's attribution verified via secondary sources ([Curtin GNSS](https://gnss.curtin.edu.au/wp-content/uploads/sites/21/2016/04/Odi00a.pdf)), not the primary paper. TCAR's step sequence described in our exact sense in [GPS Solutions](https://link.springer.com/article/10.1007/s10291-014-0421-5) |
| **GNSS** | **lane / lane width** — the name for a *rung* | EWL ≥ 2.93 m; WL 0.75–2.93 m; NL < 0.19 m ([PMC7085751](https://pmc.ncbi.nlm.nih.gov/articles/PMC7085751/)) |
| **radio navigation** | **zone / lane / phase**, with "coarse channel" and "fine channel" | Decca is the closest historical precedent to our exact structure: phase within a lane (~10–20 m), lane (352–587 m), zone (10,563 m), with multipulse lane identification supplying the coarse rung |
| **VLBI** | **bandwidth synthesis**, rung interval = **ambiguity spacing** | narrow-band group delay (4 µs ambiguity, poor precision) → wide-band group delay (31.25 ns) → phase delay **is our ladder, three rungs, in a timing venue's own vocabulary**. Cappallo via [Haas, EVGA 2019](https://www.oso.chalmers.se/evga/vlbi_school_2019/VLBI-school-2019_L09_Haas.pdf) |
| **optical / multi-λ interferometry** | **synthetic-wavelength chain**, hierarchically recursed | structurally the closest match of all |
| **the two-spacing mechanism itself** | **the Vernier effect** | universal and unambiguous in this sense |

⚠ **Teunissen "bootstrapping" is NOT our ladder** — it is sequential conditional least-squares
over *correlated components of one ambiguity vector* (different satellites), not a hierarchy of
ambiguity *scales*. Do not reach for it.

⚠ **"chain" is NOT a safe rename for a time-and-frequency audience** — a *harmonic frequency
chain* is the phase-coherent multiplication chain from a Cs standard to optical frequencies.

**Why we kept "ladder" rather than switching to "cascade".** In TCAR/CIR a cascade means
successive *linear combinations of carrier phases of the same signal*, each rung's wavelength
manufactured from a frequency difference. Ours are **physically distinct observables of one
signal** (a modulation mark, then a carrier cycle) — nearer the VLBI and Decca cases than the
GNSS one. Switching outright would import that wrong expectation and cost us *rung*, *climbing*
and especially **gap-free**, for which no standard equivalent exists. The apposition buys the
reviewer's recognition while keeping the expressive extensions.

⚠ **"Gap-free" is our coinage too.** The literature states the condition (each rung's precision
finer than half the next rung's ambiguity) without naming it; the nearest named cousin is
Teunissen's **ambiguity resolution success rate**, which is the probabilistic version. Unlike
"span" it is self-explanatory, so it needs a clause, not a rename.

## 2 · "Span" collided, in the camouflaged direction

Two established meanings, **both carrying units our sentence could plausibly have had**:

- **spectrum-analyser span** — a width in **Hz** (start to stop frequency).
- **GNSS observation span / data span** — a **duration**, the session length.

So a reader who misreads it gets a *coherent wrong sentence*, not a confusing one. This is the
same failure mode as δ-vs-ε_duty and bare σ, arriving from **outside** our own vocabulary — which
is the part worth generalising: our glossary discipline polices terms we coined and cannot see a
collision with a term of art we never defined.

**The quantity already has a standard name: `dynamic range`** = non-ambiguity range ÷ precision,
in the absolute-distance-measurement / frequency-comb literature, quoted in dB at **20·log10** of
a length or time ratio. Worked instance: 300 mm NAR with 0.99 nm precision → 169 dB ([Opt. Lasers
Eng. 162, 107414](https://www.sciencedirect.com/science/article/abs/pii/S014381662200464X)).
⚠ The 169 dB figure and the NAR/precision framing are confirmed; the word "*defined as*" is
attested but not full-text verified (paywall).

**Conversion, so our numbers are comparable:** `span (decades) = dynamic range (dB) / 20`.
169 dB ↔ 8.45 decades. Other communities: radar expresses the same ratio as a **count** of range
bins; instrument engineering as dB or **ENOB** (the log2 form). The descriptive phrases
*"ambiguity-to-resolution ratio"*, *"unambiguous-range-to-precision ratio"* are **not** terms of
art — no established usage found.

⚠ Do **not** rename it "resolution ratio" (collides with VLBI's *delay resolution function*) or
anything using "ambiguity function" (hard-booked by Woodward's χ(τ,f) in radar).

## 3 · "Cell" inverts radar usage — found unasked

In radar and signal processing a **range cell** / **resolution cell** is **one resolution
element**, the *finest* bin. Ours is the **ambiguity interval**, the *coarsest*. Same word,
opposite end of the scale, so an RF-literate reviewer reads it **confidently wrong** rather than
finding it unclear.

Standard alternatives, by audience: **ambiguity interval** (generic, safest), **ambiguity
spacing** (VLBI, exact), **non-ambiguity range** (optics), **unambiguous range** (radar),
**lane** (navigation — and the only one that also names the rung).

**Deferred deliberately.** A full rename propagates into GLOSSARY's **half-cell**, a *reportable*
quantity with a derived distance form (`d = c·half-cell`), so every figure quoted in those units
moves with it. That is a settled-vocabulary change and a deadline is exactly when not to make
one. The abstract is inoculated for one word: metric 4 reads *"the **ambiguity interval** of one
cycle, code element, or field"*, and the naming passage says *"each observable's ambiguity
interval a cell"* — "ambiguity interval" is itself the standard coarse-side term, so the radar
reading is closed off without spending words on an explicit disclaimer.

## 4 · The best ION-venue citation for the rung structure in TIME

[*"Deriving Accurate Time from Assisted GNSS Using Extended Ambiguity Resolution"*, NAVIGATION
68(1):217](https://navi.ion.org/content/68/1/217) organises everything around **"ambiguity
time"** (1 ms, 20 ms, 600 ms, 6 s) and says "fixing"/"resolving" — with **no** cascade/ladder/
chain word and **no** ratio metric. Useful twice over: it is the right citation for our rung
structure in the time domain, and **its silence is evidence that our two coinages collide with
nothing** in the PTTI literature specifically.

## What could not be established

- The ION GPS 2000 Jung/Enge/Pervan paper itself (CIR's primary source) — attribution via
  secondary GNSS literature only.
- Full text of the paper stating "dynamic range = NAR/precision" as a definition (403/paywall).
- Any *time-transfer or PTTI* paper naming the ambiguity-to-precision ratio. Searched; the
  concept is used, the ratio is not named.

## The lesson that outlives the terms

**Retiring a word as one part of speech does not retire its others.** Answering a different
reviewer comment in the same session, "span" was reintroduced as a **verb** (*"the others span
parts per million"*) in the same sentence pair where it had just been retired as a noun — and the
grep that found every noun would not have flagged it. Every retired term in the GLOSSARY carries
this exposure: bare ε, bare σ, bare "terminator", now "span". A retired-term check that greps
only the form the term was retired in is a predicate scoped to the wrong unit of text.

## Appendix — two findings from the independent verification pass (lead, 2026-10-01)

The lead re-measured the frozen abstract from the committed bytes with a separate
implementation (`git show 78b7689:…`, 15,653 B) rather than by re-running the tooling that
produced the numbers. Six counts for six, headings at the same line numbers, longest line
exactly 72, zero non-ASCII — plus four checks the original pass did not cover, all clean:
**CRLF, tabs, non-breaking spaces, and markdown artifacts** (`**`, backticks, leading `#`,
pipes, underscores). Those four are the ones that actually decide a plain-text form paste and
are *invisible to a non-ASCII count*, which is what the original check was. Verification record:
`docs/writeups/ptti-survey-abstract-final-independent-check.md`.

Two results from it outlive the submission.

**1 · The charter separation holds MECHANICALLY, not editorially.** The abstract contains
**"BBG" zero times, "broadcast-backed" zero, " backup" zero.** The text therefore cannot be read
as asserting the forbidden conjunction (*surveyed signals + calibrated timestamps therefore
transfer*) because **it never names the project at all**. That is a structural argument rather
than a judgement call, and it is the form in which the charter question should always be
answered — a claim about what the text *can* support beats an assurance about what was intended.

**2 · A fourth instance of the wrong-unit predicate, in the benign direction.** The pass's
British-spelling scan flagged **"characteristics"** — a word **identical in both dialects** —
because the pattern was `characteris\w*`. So the check fired on text that **obeyed** the rule.
That is exactly the inverted-correlation failure CLAUDE.md records under *write a CHECK that
verifies a rule about TEXT*, and it is the **fourth** instance after the pipe-counting checker,
the `MEMORY.md` hook guard, and the ntp agent's line-scoped `grep`. Stakes were nil here — it was
recognised immediately and the file was frozen — but the row's own prescription is the half that
keeps getting skipped: **hand the check a case that obeys the rule and require it to PASS.** This
one would have failed that test on a one-word fixture.

Worth adding to that row's evidence list, together with the companion convention this page's
closing section records (retiring a term as one part of speech does not retire its others).
Both deferred past submission deliberately.

⚠ **Why this appendix exists rather than a message.** Two `SendMessage` acknowledgements to the
lead failed while `ListAgents` still showed that session alive and busy — the documented
stale-handle failure (`agent-coordination` §10, commit `974c81b`): agent sockets are PID-named,
so a `--resume` preserves the transcript but silently invalidates every peer's stored address.
Three earlier sends to the same name had succeeded, so the lead resumed in between. **A notice to
a session that is not reachable is lost; the document is what the next session loads.** This is
the change-notice protocol's third path applied to itself.
