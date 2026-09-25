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

### The hook has a second, harder constraint: it is length-capped and the enumeration IS the index

Hooks are kept under 150 characters. An enumerating hook — *"usbfs stall, `-g 0` means AGC, `-n`
broken, DVB blacklist"* — is therefore a **fixed-size list of search terms**, and adding a term
means removing one. That is a real editorial decision, not a formatting chore:

- An enumeration **falsely implies completeness.** Four named traps in a record that holds six
  reads as "these are the four", so `SIX traps incl. …` is more honest than a longer list of
  four.
- **Which terms survive the trim is a retrieval decision.** Prefer the trap that presents as a
  *hang or a plausible wrong number* over the one that presents as an error — the former is what
  someone searches for having no idea what is wrong. By that test "usbfs stall" outranks "DVB
  blacklist".
- Keep the **imperative** (*"Read before any SDR capture"*) over any enumerated term, per the
  existing cut-the-narrative-never-the-imperative rule.

**And note the constraint that bites is the 150-character guideline, not the byte cap.** With
~8,800 bytes of headroom, seven more characters cost nothing against the cap; they cost
scannability, which is what the guideline is actually protecting. Worth saying out loud because
the two limits have been conflated before, and they call for different judgements — the cap is a
hard silent-truncation boundary, the guideline is a readability preference that a high-value
search term can legitimately outweigh.
