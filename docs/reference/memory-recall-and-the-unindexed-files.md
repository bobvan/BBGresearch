# Are un-indexed memory files still recalled? — OPEN, and it gates any `MEMORY.md` trim

**Status: open, and it is the question that decides whether un-indexing a memory file is a tidy-up
or a deletion.** Recorded 2026-09-25 because a proposal to un-index ~163 of 180 files rests on the
answer and asserts it without testing.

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

## There is already a natural experiment on-box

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

**Suggestive, not conclusive** — recall depends on relevance scoring that is not visible from inside
a session, and a null observation in one session is weak. But it is the only evidence available and
it points toward index-driven.

Note also that `CLAUDE.md`'s trigger index already sends a reader to `comb-frequency-choice` for
anything about comb frequency or epoch. That pointer is either harmless or already broken, depending
on the same answer.

## The test, which is cheap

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
