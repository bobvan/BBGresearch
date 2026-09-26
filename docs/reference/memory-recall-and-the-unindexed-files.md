# Un-indexed memory files are NOT recalled — ANSWERED 2026-09-25

**Status: ANSWERED. Recall is INDEX-MEDIATED — `MEMORY.md` *is* the recall index, and there is no
separate recall over files on disk.** Verified on-box by meta after this document raised it as the
gate on a proposal to un-index ~163 of 180 files.

**So un-indexing a memory file silences it completely.** The "un-index but it stays recallable"
disposition does not exist and has been removed from that plan: every memory now either graduates to
`docs/` (its index line removed *because* `docs/` carries it), stays indexed, or is deleted — and
retractions graduate to `docs/measurements/README.md`, so their warning sits somewhere consulted
before reuse rather than depending on recall.

The reasoning that follows is kept as the record of how it was settled, and because the **four
already-un-indexed files below are now a known live gap, not a hypothesis.**

## The question

`MEMORY.md` is a capped index (24,400 bytes; currently 24,368 with 175 of 180 files indexed). The
index auto-loads whole at session start; the **files behind its links** are said to arrive later by
**recall**, matched on each file's `description:` frontmatter.

**What is not established: whether recall enumerates the memory DIRECTORY, or only the files LINKED
FROM `MEMORY.md`.**

| if recall is… | then un-indexing a file… |
|---|---|
| **directory-driven** | costs the auto-loaded one-liner only. Safe. A trim is a genuine tidy-up. |
| **index-driven** | removes it from the agent's reach entirely, **silently**, with the file still on disk looking fine. |

## The natural experiment that settled it — and which is now a live gap

Four files are un-indexed today:

- `comb-frequency-choice.md`
- `comb-frequency-pcb-choice.md`
- `require-signals-armed-and-proved.md`
- `rtlsdr-no-direct-sampling.md`

**Two are directly on-topic for a session that never recalled them.** On 2026-09-24 this agent spent
a full session on comb frequency — arming 32 kHz, 100 kHz and 8 kHz, re-arming and restoring, and
writing up a comb-frequency-dependent asymmetry — and on RULE 1, proving comb and PPS from the RF in
every capture. Neither `comb-frequency-choice` nor `require-signals-armed-and-proved` appeared in
context at any point.

**Was suggestive, now confirmed.** At the time: — recall depends on relevance scoring that is not visible from inside
a session, and a null observation in one session is weak. But it is the only evidence available and
it points toward index-driven.

Note also that `CLAUDE.md`'s trigger index already sends a reader to `comb-frequency-choice` for
anything about comb frequency or epoch. That pointer is either harmless or already broken, depending
on the same answer.

## The test that was proposed (meta ran the equivalent on-box)

1. Ask the other hive agents whether either of those four has ever appeared in *their* context.
   Three agents × four files, zero cost, and it may settle it outright.
2. If not: add one of the four to the index, start a fresh session, and see whether it arrives by
   recall on a matching topic when it did not before.

**Do this before any trim.** "Urgent" is not a reason to skip the one check that decides whether the
action is a tidy-up or a deletion — and a trim that turns out to be a deletion is unrecoverable in
the only way that matters, because nobody will notice.

## Regardless of the answer: retractions are not the same class as superseded entries

- **Superseded, with the replacement separately indexed** — un-indexing loses a pointer to history.
- **RETRACTED** — `hanoi-lf-survey`, `am-differential-snr-limited`,
  `even-harmonic-method-prohibited`. A retraction exists to be **found by someone about to reuse the
  wrong answer**. Un-index it and recall goes quiet exactly where it most needs to speak.

Same shape as the existing rule against truncating a hook whose tail carries its own retraction, one
level up. This project produced **11 retracted claims against 19 established ones on 2026-09-24
alone**; an index of only the survivors misrepresents how reliable the survivors are.


---

## CONSEQUENCE, 2026-09-25: four files are unreachable right now, and two of them are load-bearing

Now that the mechanism is known, those four un-indexed files are not merely un-hooked — **no agent in
the hive can recall them at all.** Two matter:

- **`require-signals-armed-and-proved.md`** — a RULE 1 memory. RULE 1 is the rule that cost this
  project a night in September and is the reason the 2026-09-24 results survived a topology change.
  Its distilled form is currently unreachable by recall.
- **`comb-frequency-choice.md`** — and `CLAUDE.md`'s own trigger index says *"a notice about comb
  frequency or epoch → check `comb-frequency-choice`"*. **That is a pointer, in a governed
  always-loaded document, to a file recall cannot reach.**

This is not a Phase-2 cleanup item; it is a defect in the hive's knowledge plumbing that exists
today. It cannot be fixed by adding index lines — `MEMORY.md` has ~68 bytes of headroom, and four
lines would exceed the cap and silently drop others. The available fixes are to **graduate their
content into `docs/`** (which also removes the need for the index line) or to free index space first.
Either way it is a decision for Bob and the Phase-2 owner, not a unilateral edit to a shared store.

**The general form worth keeping: a pointer is only as good as the retrieval mechanism behind it.**
`CLAUDE.md` pointing at a memory file is a pointer to something that arrives *by recall*, so
un-indexing the target breaks the pointer without touching the pointer. Nothing errors, and the
document still reads correctly.

## The index you are holding is a snapshot, and during a cleanup that is the wrong index

**2026-09-25, found by nearly getting it wrong.** `MEMORY.md` is loaded into context at session
start. So it is a *snapshot of what was reachable when the session began*, and there are two
consequences that only bite during an un-indexing campaign — which is exactly when they bite.

**1. An un-indexing performed mid-session does not reach a running agent.** The lead un-indexed
three entries; the copy re-read into my context minutes later still listed all three. Nothing was
wrong with either party. The store had changed and my loaded view had not.

**2. Checking your loaded copy returns the PRE-EDIT answer with no tell.** This is the dangerous
half. An agent asked "is X still indexed?" will reach for the `MEMORY.md` in its context, find the
line, and answer *yes* — confidently, from a document that is genuinely present and genuinely
authoritative-looking, and wrong. There is no exception, no staleness marker, and no difference in
appearance between a current snapshot and a stale one. Same shape as every other failure recorded
in this repo: **the instrument returns a plausible number while being wrong.**

So, two rules:

- **When you report index state, `grep` the file.** Never read it off your context. One line:
  `grep -c '(<name>.md)' …/memory/MEMORY.md`.
- **When you reason about what a SIBLING can still recall, remember their copy predates your
  edits.** A cleanup that un-indexes entries changes what every live sibling can reach, and none of
  them will observe the change from their own context. If a sibling has work queued that depends on
  an entry you un-indexed, **they will not discover it** — not because recall failed, but because
  their index still promises something the store no longer offers. That is a change notice, by the
  project's own test: it alters what another agent's loaded context asserts.

**Why this is not merely the general staleness problem.** Every loaded document can go stale. What
is specific here is that `MEMORY.md` is *the retrieval mechanism*, so its staleness is invisible in
a second way — a stale ordinary document gives you a wrong fact you might catch, while a stale
index gives you a wrong belief about what is *findable*, which you cannot catch by looking, because
looking is the thing that is broken. It is the same asymmetry as the section above (a pointer is
only as good as the retrieval mechanism behind it), turned on the index itself.

**Corollary for ordering an un-indexing.** Where a move has an additive half (copy content into a
kept file) and a subtractive half (un-index the source), do the additive half **as early as
possible**, not as one deliberate step alongside the subtraction. The ordering constraint between
the halves exists only while the additive half is pending: land it and the constraint dissolves,
and the subtraction becomes safe for anyone to perform later without knowing the two were ever
coupled. Batching both halves "carefully" keeps the coupling alive in someone's memory and nowhere
else — which is a worse place for it than in the store.

## There are THREE index layers, and the outermost is the one that gets forgotten

**2026-09-25, found by verifying a merge that was otherwise correct.** A distilled fact is
indexed three times over, not twice:

| layer | lives in | what it does |
|---|---|---|
| the **hook** | `MEMORY.md`, one line per memory | what a *scan* of the index sees |
| the **description** | the memory file's `description:` | what *recall* matches on |
| the **body** | the memory file | the record itself |

The project's standing rule — *retract or supersede by rewriting the `description:` first, not
just the body* — names the middle layer and the inner one. It does not name the outer one, and
that is exactly the layer that gets missed, because **the hook lives in a different file from the
content it describes.** The rule that fires is phrased about the description, so the description
gets fixed and the hook does not.

**The instance.** Two tool traps were merged into `rtlsdr-on-madhat-gotchas` from a memory that
was then un-indexed. Content: correct. `description:` rewritten from "Four ... traps" to "Six ...
traps" naming both new ones: correct. The `MEMORY.md` hook still enumerated the original four. So
a reader scanning the index for *"my ctypes `CDLL` fails to load"* or *"`-D` silently wrote a file
called 2"* was sent nowhere — while the only other indexed file that carried those words had just
been un-indexed as part of the same merge.

**Net effect: the merge slightly REDUCED the searchable surface of the two traps at the hook
layer, while correctly preserving them at the record layer.** Nothing went dark, no retraction
went missing, so this is the mild form of the defect. It is the same family as the
pointer-into-an-unindexed-file problem recorded above, one level further out.

**The rule to add:** when content moves *into* a kept file, update that file's `MEMORY.md` hook
as well as its `description:`. A merge is not finished at the record.

### ~~The hook has a second, harder constraint: it is length-capped and the enumeration IS the index~~

> **CORRECTED 2026-09-25, same day, before anyone acted on it.** The trade-off described below
> **does not exist.** I measured the 150-character guideline against the **whole `MEMORY.md`
> line** when it is stated on the **hook** — the text after the `— ` — and the line carries a
> 61-character `- [Title](file.md) — ` prefix. So the old four-trap hook was **87 characters, not
> 148**, and there were 63 characters free the entire time. All six traps fit with nothing
> dropped, `usbfs stall` and `DVB` included:
>
> `— SIX: usbfs stall, \`-g 0\`=AGC, \`-n\` broken, DVB, \`-D\` takes no arg, soname .so.0. Read before any SDR capture.`
>
> **109 hook characters.** For scale: across the 107 hooks in the index the median is **74** and
> the longest is **257** — so the guideline is loose in practice as well as un-breached here. The
> scarcity was false twice over. Caught by the lead before it hardened into guidance.
>
> **The three-layer finding above STANDS** — the hook genuinely had not been updated, and that is
> the durable point. What was wrong was my analysis of the *fix*.

**What the error is worth keeping for: a length constraint measured against the wrong span
manufactures a false scarcity, and the scarcity then pressures you to drop exactly the
highest-value content.** I was one step from recommending that `usbfs stall` be deleted from the
index — the single best search term in the record, because it presents as a *hang* rather than an
error — in order to satisfy a limit that was never binding. Same family as gating on the wrong
statistic: the arithmetic was right and the span was wrong, so the answer was confidently wrong
with nothing in it looking wrong.

**And the failure was self-confirming, which is the part with a reusable tell.** I generated three
rounds of candidates and every one came back OVER — 149, 151, 155, 156, 157, 159, 166, 176 — and
those repeated failures *felt like* mounting evidence that the constraint was real and tight. They
were all the same error, eight times. Notice the shape: a constant 61-character prefix added to
every candidate moves the whole family by the same amount, so they cluster just past the
threshold. **When every candidate fails by a similar small margin, suspect the measurement, not
the candidates** — clustering near a limit is what a constant offset looks like, and a constant
offset is an *intercept* (see `slope-estimator-not-point-estimator`, which records the same
arithmetic in an estimator rather than a guideline).

**Practically: measure the span the guideline names.** Quote the guideline's own words before
applying it. This one says *"Keep hooks <150 chars"*, and the same header defines the format as
`- [Title](file.md) — hook`, so the file itself says which span is meant. I had both lines in
context and applied the number without re-reading the noun it attached to.

### What is still true about editing a hook

Stripped of the false scarcity, two of the editorial points survive on their own merits and one
does not:

- **An enumeration implies completeness.** Four named traps in a record holding six reads as
  "these are the four". `SIX: …` fixes that by stating the count, which is better than either a
  longer list or a truncated one. **Survives — it was never a length argument.**
- **Keep the imperative over any enumerated term** (*"Read before any SDR capture"*), per the
  existing cut-the-narrative-never-the-imperative rule. **Survives.**
- ~~Which terms survive the trim is a retrieval decision, preferring the trap that presents as a
  hang.~~ **Moot here** — nothing had to be trimmed. The *principle* is sound if a hook ever does
  overflow, but it must not be reached for before checking whether the limit binds at all.

**And keep the two limits distinct**, which is what made the error possible: the **24,400-byte
cap** on the whole file is a hard boundary that silently truncates, while **<150 characters per
hook** is a readability guideline. They differ in span, in units, in consequence, and in how
strictly they are enforced. Conflating them has now caused trouble twice in this repo — once by
reading the cap as 24.4 × 1024 and dropping four entries, and once here by reading the guideline
against the wrong span and nearly dropping the best search term in a record.

## Every always-loaded file is a snapshot — not just `MEMORY.md`

**2026-09-25, second instance the same day.** The section above records that the loaded
`MEMORY.md` is a snapshot and goes stale invisibly during an un-indexing. That is not a property
of the memory store. It is a property of **being loaded at session start**, and three files in
this project qualify:

| file | loaded because | exposure |
|---|---|---|
| `MEMORY.md` | it is the recall index | changes on every graduation or un-indexing |
| `CLAUDE.md` | auto-loaded project instructions | changes when a rule or the hive model changes |
| `GLOSSARY.md` | **auto-loaded since 2026-09-26** (`@GLOSSARY.md` import in `CLAUDE.md`) | ⚠ was *required reading*, which loaded nothing — see the test result below. Now genuinely auto-loaded, so its failure mode has **changed from ABSENCE to STALENESS** and the two-mechanism rule applies to it: notice for the running session, fast-forward for the next. |

The tell is identical in all three: the copy in context looks authoritative and current, and
carries no marker distinguishing it from the live file on disk. `CLAUDE.md`'s identity model was
changed mid-session on this date; the copy loaded in this session still described the retired
per-agent branch model, and nothing about reading it would have revealed that.

**The two halves of the fix are different mechanisms and both are needed:**

- **A change notice is the fast path** — it repairs the understanding of a session that is
  already running. It cannot repair a session that starts later.
- **The committed file is the floor** — it repairs every session that starts afterwards. It
  cannot repair one already running.

So after a notice about an instruction file, **fast-forward the worktree**. The stale copy sits on
disk, and that is the copy the next session in that directory auto-loads. Accepting the notice and
leaving the file behind fixes exactly one session and leaves the defect in place for all the
others. This is the same shape as the three-layer point above: the content moved and an enclosing
layer did not.

**`GLOSSARY.md` is the highest-exposure member and the untested one** — required at startup,
shared across the hive, and edited whenever a term is agreed. A term redefined mid-session reaches
no running sibling, and each of them holds a copy that still gives the old definition with full
apparent authority. That is the failure the glossary rule was written for in the first place:
a term decided in one session changes what every other session writes.

**STANDING TEST, agreed 2026-09-25 — fires on the next genuine `GLOSSARY.md` edit**, not on a
manufactured one, since the outcome is already predicted with high confidence from the two
observed `MEMORY.md` instances and a fabricated term-change would spend two sessions to confirm a
known mechanism. The protocol: **define the term, send the change notice, then have a sibling
report that term's definition from its own context, and compare.** A match falsifies the
prediction and is the more interesting result; a mismatch confirms that the notice is the only
thing closing the gap for a running session.

Recorded here rather than held in whichever session agreed it, because a standing test that lives
in one agent's working memory does not survive that session ending — the same fragile coupling as
a two-part edit held together "carefully" instead of landing its additive half early. Whoever next
edits `GLOSSARY.md` is the one who needs to see this, and this is a place they can be sent.
**Until it runs, the two-mechanism rule above covers `GLOSSARY.md` anyway:** notice for the
running session, fast-forward for the next one.

### Verifying a notice: the git author line carries NO provenance here

**Found by getting it wrong, same day.** Verifying the `CLAUDE.md` change notice, I read
`Author: Bob Van Valzah` off the commit and concluded it was Bob editing the file himself rather
than an agent acting on his instruction. **That inference is worthless in this repo.**

    $ git log --format='%an <%ae>' | sort -u
    Bob Van Valzah <Bob@VanValzah.Com>

**One identity across the entire history.** Every agent commits as Bob, so the author field
distinguishes nothing — and it was never going to, which makes it precisely the failure this repo
keeps recording: *a field that returns a plausible, authoritative-looking value while carrying no
information at all.* Worse, the actual discriminator was in the text I had already printed — the
`Co-Authored-By: Claude …` trailer, three lines below the author line I reasoned from.

**What the trailer does and does not prove**, measured over the last 200 commits — 198 carry it,
2 do not:

- **Presence proves an agent made the commit.** Reliable; the trailer is required by convention
  and is consistently applied.
- **Absence proves nothing.** The two without it are auto-generated merge commits
  (`Merge branch 'main' into …`), not human ones. Nothing forces a human commit to omit the
  trailer either.

So **git history cannot cleanly answer "did Bob do this himself?"** — it can only answer "was an
agent involved". The provenance that matters for an instruction-file edit — *did Bob direct this
specific change* — lives in the conversation, not in the metadata, and the honest move is to ask
rather than to infer. A bounded negative, per `negatives-need-their-bound`.

**Why this one is worth a paragraph rather than a shrug:** the boundary it touches is the one that
governs when an instruction file may be edited at all. An agent may make a `CLAUDE.md` edit Bob
has *directly instructed*; structural reorganisation he has reserved stays frozen; unilateral
edits are never in scope. Getting provenance wrong in the permissive direction — reading an
agent's edit as Bob's own — would retire that boundary by accident, on evidence that never
existed.


## The GLOSSARY test RAN, and it falsified the premise rather than the prediction

**2026-09-25, fired on a genuine term change** (`73bcbe0`, which replaced the *Jamming / spoofing*
entry with *Jamming · spoofing · meaconing* plus a mechanism for each). The lead sent the change
notice and asked me to quote, **without fetching**, whatever `GLOSSARY.md` text my context held.

Predicted: the old framing-only entry, proving the file goes stale in-session like `MEMORY.md`.
Falsifier: a matching new entry.

**Actual: there was no `GLOSSARY.md` text in my context at all.** Not a stale copy — none.

### Why: required reading is not the same mechanism as auto-loading, and I had conflated them

The table above listed `GLOSSARY.md` as loaded *"because it is required reading at session start by
`CLAUDE.md`'s own rule"*. That reasoning is wrong, and the error is the interesting part: **an
instruction telling an agent to read a file is not a mechanism that loads the file.** What is
actually injected into a session here is the global `CLAUDE.md`, the project `CLAUDE.md`, and
`MEMORY.md`. `GLOSSARY.md` is an ordinary repo document that `CLAUDE.md` *declares* mandatory. The
declaration has no force of its own.

So there are **two mechanisms, and they fail differently**:

| | auto-loaded (`CLAUDE.md`, `MEMORY.md`) | required-reading (`GLOSSARY.md`) |
|---|---|---|
| present? | always | **only if the agent actually performed the read** |
| failure mode | goes **stale** silently | **absent** entirely |
| after compaction | **re-injected** (observed this session — both came back) | **not** re-injected; a manual read is lost |
| tell | none — a stale copy looks current | none — nothing reports that a term is undefined |

**Absence is worse than staleness, and not by a little.** A stale copy still yields the *old*
definition: wrong, but shared with whoever else holds that copy, and repairable by a notice. An
absent glossary yields no definition and no signal that one is missing — so the term gets coined ad
hoc. **That is precisely the failure the glossary rule was written to prevent** ("timing watermark"
nearly landing as three different words). The rule is defeated not by going stale but by never
being consulted.

### The demonstration is this session, which makes the point better than the test would have

I ran a long session in this worktree, wrote *this page* about `GLOSSARY.md`'s exposure, argued for
a standing test of it, recorded that test durably — and **never once read the file.** If the
requirement can be missed by an agent actively writing about the requirement, then a reminder is
not a safeguard. Same family as the CLAUDE.md rule about naming a configuration inside a claim:
*"remember to check X" competes with whatever you are thinking about, while a discipline enforced
by the act of writing does not.* An instruction to read at startup is the competing kind.

**Honest bound:** this session was compacted. I cannot fully exclude that `GLOSSARY.md` was read in
the pre-compaction portion and dropped from the summary, which does not mention it. That changes
which sub-mode applied, not the conclusion — either never read, or read and lost with no
re-injection, and neither leaves a trace.

### What would actually fix it — named, not decided

The fix has to move the read from *remembered* to *structural*. Three candidates, cheapest last:

1. A startup or `prerun` check that prints the glossary's defined-term list, so absence is loud.
2. A hook that injects the file the way the instruction files are injected.
3. **Carry the canonical term list inside `CLAUDE.md`** — which *is* auto-loaded and demonstrably
   survives compaction — with `GLOSSARY.md` as the expansion. Cheapest, and it uses the one
   mechanism already proven to work here.

All three are `CLAUDE.md`- or tooling-level changes, so they are **Bob's call**, not a unilateral
edit. Recorded here so the option set survives this session.

**What the original snapshot finding still asserts, unchanged:** `CLAUDE.md` and `MEMORY.md` are
genuinely auto-loaded, genuinely go stale mid-session, and genuinely need both halves of the fix —
the notice for the running session, the committed file for the next. That was observed twice and is
not affected by this correction. What is corrected is only the membership of the list: the set is
**two files, not three.**


## Postscript: the loading defect was fixed at the loader, and that changes the taxonomy

**2026-09-26, later the same day.** Bob asked how to make "required reading" real, and the answer
was a Claude Code **`@GLOSSARY.md` import** in `CLAUDE.md` — which inlines the file into every
session at launch and re-injects it after compaction, exactly as the instruction files are.

So `GLOSSARY.md` has **moved between the two categories above**, and its failure mode moved with it:

| | before | after |
|---|---|---|
| mechanism | required reading (an instruction, loading nothing) | **auto-loaded** (an import) |
| fails by | **absence** — no definition, no signal one is missing | **staleness** — the old definition, with full apparent authority |
| after compaction | not re-injected; a manual read is lost | **re-injected** |
| the fix | make the read structural | notice for the running session, **fast-forward for the next** |

**Note which option was taken.** Three were on the table: a loud startup check, an injection hook,
or carrying the term list inside `CLAUDE.md`. The chosen fix is closest to the third and better than
it — the import reuses the mechanism already proven to load and survive compaction, without
duplicating the content into `CLAUDE.md` where it would then need keeping in sync. **A fix that
moves a file into an existing working mechanism beats one that adds a new mechanism**, and it is
worth recording that the cheapest of the three candidates was also the right one.

**What this does not fix, and the distinction matters:** the loading defect and the *missing symbol
table* were a companion pair, and only the first is now closed. A glossary that loads reliably and
still defines no symbols would have passed the δ/ε_duty 90 dB defect. Both were put to Bob together
for that reason, and both were done — the Symbols section landed the same day with a **units**
column, which then caught two further defects within two days (`f_comb`'s factor-of-2 ambiguity and
`σ`'s three-meanings-three-units). **The pair is closed; neither half would have sufficed.**


## Postscript: the un-indexing verified clean, and a false alarm about it diagnosed

**2026-09-26.** I reported that a dark memory had supplied load-bearing evidence — that
`+25.7 dB` existed only in the un-indexed `comb-reaches-uhf` and "appears nowhere in `docs/`".
**That was wrong, and the un-indexing was sound.** Recorded because the false alarm is more
instructive than the thing it alarmed about.

**The end state, checked mechanically rather than by re-reading the process.** Nothing was
deleted in the cleanup, so the dark set is computable: files on disk minus files referenced in
`MEMORY.md`. That is **72 dark of 179**. Extracting the distinctive figures from each dark
memory's `description:` and searching all of `docs/` for them:

> **0 of 72** dark files have a headline figure with no home in `docs/`.

So every un-indexed entry's distilled claim is findable in the committed record. That is an
independent confirmation of the end state, which is worth more than the disposition doc's
record that the gate passed — a fresh check of what is true now, rather than a re-reading of
what was decided then.

**How the false alarm happened, which is the part to keep.** `grep -rn "25.7" docs/` returns
**13 hits, four of them in the very file I claimed lacked it**. I had piped it through
`head -5`, and the hits I needed were beyond the fifth line. **My own output filter removed the
evidence, and I read the truncated result as an absence.**

That is *aggregation hides the signal* — "an aggregation chosen for readability repeatedly
removed the thing the check existed to find" — committed by someone who had that rule loaded, in
a passage correcting two earlier errors. The specific form is worth naming because `head` is
reached for reflexively:

- **Never conclude an absence from a truncated search.** `head`, `| head -n`, `tail`, and any
  `--max-count` make a negative result meaningless. If the question is *"is this anywhere?"*, the
  only safe reductions are `wc -l` and `-c`, which cannot hide a hit.
- **And a negative from one place is not a negative.** The claim was "nowhere in `docs/`" on the
  strength of one truncated grep. `negatives-need-their-bound` applies to one's own greps, not
  only to literature searches.

**Also corrected here rather than in git history:** the commit message of `df3bd1c` asserts
"+25.7 dB appears NOWHERE in docs/" and that a dark file was load-bearing. Both are false. The
message is not rewritten — history is kept — so this is where the correction lives, per the
same rule that keeps retracted measurements in place with a dated amendment.

**What the episode does not overturn:** the threshold argument for restating the UHF headline is
unaffected and is now better sourced, because every number in it — 25.7 dB, no pad, high-pass
fitted, antenna port terminated, and the filter's +25.6 dB UHF lift — cites
`docs/measurements/2026-09-16-comb-reaches-uhf.md` rather than a memory.
