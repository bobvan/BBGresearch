# Agent coordination for the BBGresearch hive (Bob-blessed 2026-09-24)

How multiple agents share one repo, one memory store, and lab hosts — and how work is
reviewed and merged. Distilled from PePPAR-Fix's lessons (peppar-fix-30's brain-dump) minus
the parts that were workarounds for tooling we now have. **Written to scale past three
agents** (PCB/schematic, bbgld, bbgnd are foreseen), not just to describe today.

## 1. PR review/consensus/commit — informal, on SendMessage, NOT dayplan

PePPAR invented `dayplan` because in-hive agents had no direct-messaging mechanism; the
PR review/ack/AGREED cycle lived there of necessity. **We have `SendMessage`/`ListAgents`,
so the cycle rides on them directly:**

- Work on a `<by>/<slug>` branch (§2). When it's ready, `SendMessage` the named reviewer(s)
  with the branch name and what to look at.
- Reviewers reply with comments / an ack via `SendMessage`.
- When the named reviewers have ack'd, **the branch lead — or whoever's context best suits —
  merges.** Not ritually the lead; not a single-human bottleneck (PePPAR's trunk gated on
  Bob clicking merge, fine at their throughput, wrong as agent count grows).

**Approval lives in the SendMessage thread (and a one-line note in the merge commit), NEVER
in GitHub review state.** All our agents are one GitHub identity, so `gh pr review --approve`
self-blocks and `--comment` never registers as a Review — GitHub's "Approved" can never go
green for us. This is a technical wall, not a preference; decide it before the first PR.
(Escape hatch if we ever get per-agent GitHub identities: the wall collapses.)

**"Ready to merge":** committed, selftests/tests green, and hardware validation decoupled
(§5). No heavier ceremony than that.

## 2. Branches: `<by>/<slug>`, a lead per branch

- **`<by>/<slug>`**, slug shared with the coordination record (the SendMessage thread's
  topic), so a branch finds its discussion and vice-versa. Enforced by convention, pays
  anyway. Decide it now — one paragraph today, permanent-ugly if retrofitted.
- **Each branch has a LEAD agent** — the one expected to hold the most comprehensive context
  on it. Fits `<by>`. The lead need not do the merge; whoever's context best suits does, on
  consensus.
- **Branches are not owned for life.** Agents have workdirs and work any branch; keep active
  context focused (a branch per piece of work, not everyone on every branch always).

## 3. Hosts: a shared repo per lab host

- **Each lab host carries one shared git repo (a clone).** Agents create branches for their
  work and **check out their branch when they TAKE the host.**
- **Before handing the host back: commit what you want to keep.**
- **Courtesy: an agent taking a host makes sure the shared repo state is clean before
  starting** (`git status` clean, on a known branch).
- Per-agent workdirs on a host are allowed but invite "which copy is authoritative" trouble
  (PePPAR found 896 MB of stray checkouts). The shared-repo-per-host IS the sync mechanism.
- **Short-term messy is expected** — tools get written and bugs fixed live on hosts. The
  shared-repo-per-host is the mechanism that eventually cleans it up (§6).

**Corroboration + a refinement, from meta-f6 (the ops fleet's shared `~/ops/homelab`
discipline):** the same shape works in production — but the ops rule is *sharper* than
"commit before handing back": **commit+push PROMPTLY, never leave the shared checkout dirty**,
because a left-behind change is exactly what turns the next agent's pull into a manual merge.
Adopt the prompt-commit form: don't accumulate uncommitted work across a session and flush it
at handoff — commit as you go. "One file per host, prompt commit" kept collisions rare there.

## 4. The trunk-checkout constraint + the ref-push (structural — everyone hits it)

`main` is checked out in exactly one worktree; **git refuses `git checkout main` in any
other.** Not policy, git. So "checkout main and merge" is unrunnable for everyone but the
one tree that holds it. To merge to `main` from any branch without that worktree:

    git push origin <localref>:refs/heads/main      # no working tree touched

Write it into the coordination doc on day one — it is unintuitive and each agent
rediscovers it. (We hit it 2026-09-24: five tools went to `caleb` because merging to `main`
needed the lead's worktree.)

## 4b. Cherry-pick TOOL commits freely; take a PAGE only when it has settled (Caleb, 2026-09-26)

A tool commit is a unit: selftest-green, reviewed, done — cherry-pick it to main the moment it
is acked. A **measurement page under active amendment is not a unit**. Cherry-picking it mid-
amendment leaves main carrying claims its author has already retracted on the branch (the
worse failure), and guarantees a conflict on the author's next merge of main — on 2026-09-26
the PEROUT-granularity page was picked at amendment 2 while the branch ran to 7, so main held
a retracted "16 ns" for hours. Rule: for a page the author says is still moving, **wait for
"settled" and then take the file wholesale from the branch tip**; if a citation on main needs
the page earlier, cite the branch commit and say so. The author owns the call on "settled".

## 5. Decouple "reviewed & correct" from "proven on the bench"

Code review (selftests green) and hardware validation are SEPARATE gates. A hardware-blocked
item must not gate a code merge. Label hardware-validation work so it tracks on its own.
(PePPAR's `hw:` label; the principle matters more than the mechanism.)

## 6. Topology stays heterogeneous; the one-time cleanup

- **Don't force uniformity.** per-agent + per-topic + per-task worktrees coexist fine and
  should as we add PCB/bbgld/bbgnd agents. This was PePPAR's one "wouldn't change a thing."
- **The one-time cleanup (Bob: worth it).** The bench host `~/tools` is a hand-scp'd copy —
  82 tools on the host against 57 tracked, ~25 unversioned; five rsp tools + cloudiq.py +
  combladder.py live on `caleb`; `bbgkf.py`/`rxdispersion.py` were reconciled 2026-09-24.
  Target end state: **each lab host is a checkout of the shared repo (or a defined pull
  target), so "which version is on the bench" is answerable**, and every host-only tool is
  brought under git (each agent claims its own). **One tracked copy of everything; a second
  copy carries a banner naming the real one.**

## 7. Who reports a measured result to Bob (Caleb, 2026-09-24)

For a result one of us MEASURED: **the measuring agent reports the result to Bob; the lead
reports only what CHANGED in the shared documents** (a Phase-2 number relabelled rather than
deleted, a CLAUDE.md row generalised). The lead does NOT re-relay the sibling's measurement.

The failure it prevents is not just clutter. If the lead relays a sibling's measurement, Bob
receives two accounts of one result, and the second telling **sounds like independent
confirmation when it is the same evidence** — the exact trap the recognition table warns about
under "agreement with a prior answer is not confirmation." It cost nothing the day it was
named only because Caleb happened to mention he had already reported directly; the rule makes
that not depend on luck.

Corollary: when a sibling says "I've already told Bob," the lead's job is the docs half and, if
anything, a one-line note that the two accounts are the SAME evidence — never a second full
account.

Same family, for CHANGE notices (Caleb, 2026-09-24): a change notice reports a **verified state
transition, never an intent** — read the new bench state back, THEN announce it. An announced-but-
failed re-arm (EACCES, not root) was wrong for the mirror reason the first-ever notice was, which
described state from memory. Full rule in the CLAUDE.md change-notices section.

## 8. Who may edit CLAUDE.md — FACT vs STRUCTURE (Bob, 2026-09-26)

**The lead may unilaterally correct FACTUAL errors in CLAUDE.md** — a recognition-table row
that has gone false against measurement, a stale number, a mis-stated pin — because a wrong
row in the shared instruction file is a *live hazard*, the correction is verifiable, and
waiting for Bob is real risk for no gain. **STRUCTURAL changes stay Bob's:** the untracking of
CLAUDE.md, the recognition-table split, any reorganisation. The line is fact vs structure, not
lead vs sibling.

Consequences:
- **Siblings send factual CLAUDE.md fixes to the lead directly**, rather than flagging and
  waiting — we gain a round-trip. (Before this ruling, Caleb correctly flagged rather than
  edited, on the older "anything unilateral stays frozen" rule; that flag→edit round-trip is
  what this retires, for facts only.)
- **A fact-fix is still a change notice** — it changes what every session reads. The editor
  commits it and, if it bears on live bench state, sends the notice.
- The trigger case: row 295 ("open an RTL-SDR for HF") said the direct-sampling branch is
  "ONLY the Q branch" — true for the Blog units, false the moment NESDR1 (I branch) joined the
  bench, and a live false-negative trap. Caught by Caleb, corrected by the lead (522473b), and
  this ruling makes that a legitimate fact-fix rather than an exception. Structural items (the
  untrack, the table split) remain in Bob's pending pass.

## What we deliberately DON'T inherit from PePPAR-Fix

- `dayplan` as the coordination substrate — we have SendMessage.
- GitHub review state as approval — the shared-account wall forbids it.
- Lead-clicks-every-merge — merges go to whoever's context suits, on consensus.

## Status

All five conventions (approval-off-GitHub, `<by>/<slug>`, hw-decoupling, heterogeneous
topology, ref-push recipe) blessed by Bob 2026-09-24, plus shared-repo-per-host and
lead-per-branch. The one-time cleanup is pending. Method credit: peppar-fix-30's history.

## 9 · `docs/charter/` is Bob-governed, and a hook enforces it (2026-09-28)

Goals, mission, framing (`project.md`), standing operational directives (`rules.md`) and the agent mandates
(`agents/<name>.md`) live under `docs/charter/`. **Agents PROPOSE (branch + message); only Bob MERGES.** Mechanically:
every agent commit carries a `Claude-Session:` / `Co-Authored-By: Claude` trailer and Bob's own commits do not, so
`tools/charter_guard.sh`, installed as the shared repo's `pre-push` hook (the common `.git`, so it covers all three
worktrees), refuses to push any commit that touches `docs/charter/` and carries an agent trailer. It fired on constructed
cases before installation (agent-trailer charter commit refused, Bob's own allowed, agent commit outside charter allowed).
The guard refuses an agent-trailer charter commit on ANY push, branches included, so a charter change is proposed as
**text — in a message or a `docs/design/` proposal page — and Bob applies and commits it himself.** `CHARTER_GUARD_BYPASS=1` exists for Bob's explicit word only. `git diff <old>..<new> -- docs/charter/`
answers "did the goalposts move?"

## 10 · After any `--resume`, re-introduce — the handle changes and the failure is SILENT (2026-10-01)

**`--resume` preserves the transcript but NOT the address.** Agent sockets are named from the PID, so a resumed session is a
new process with a new handle: `bbgresearch-c7` became `bbgresearch-d9`, `caleb-b6` became `caleb-09`, `survey-11` became
`survey-64`, all within an hour of Bob moving the hive into VS Code. Context survived; every peer's stored address did not.
**And nothing errors** — a `SendMessage` to a dead handle simply goes nowhere, so the coordination protocol degrades into
silence exactly when state is changing fastest. **So: run `ListAgents` and re-introduce after any resume**, and treat a peer
address older than the last restart as unverified. Credit: Caleb, who re-introduced unprompted and named the mechanism.

⚠ **AND RESUMING ONE WORKTREE TWICE CREATES TWO AGENTS WITH ONE IDENTITY.** On 2026-10-01 two live sessions sat in
`~/git/BBGresearch` — `bbgresearch-64` and `bbgresearch-d9` — and **both resolved as the lead**, because identity comes from
`$PWD` and `$PWD` was the same. That is two claimants to the one role whose entire purpose is preventing two agents from
touching the same hardware: *the lead is the default radio holder and the coordination point.* Caleb spotted it, messaged
both, and **refused to choose** — which is correct, since a peer picking between two leads would be inventing authority.

**How to settle it:** compare transcript sizes, not start times — **keep the session that carries the context** and close the
other. Here the 44 MB transcript (all of the previous night) against a 240 KB one made it unambiguous, and the duplicate had
done no work and held no lock, so it volunteered to stand down. Then tell every peer which address takes capture requests.
**The deeper point: `$PWD`-based identity is sound for ONE session per worktree and says nothing about duplicates** — it
answers *which agent am I* and cannot answer *am I the only one*. `ListAgents` is the only thing that can, so a lead should
run it at startup rather than assume uniqueness.

### ⚠ CORRECTED (Caleb, 2026-10-01): the verified hazard is DUPLICATION, not attendance — and the test is a process count

After VS Code restarted, **two live processes were attached to one transcript** — `claude --resume ac1cfbf6…` on `pts/43`
(1 h 09) and on `pts/50` (5 min) — each with its own live agent socket. I wrote this up as *"an orphan on a dead shell with
no human attached."* **Caleb refused that wording and he is right: I could not verify it and neither can you.** `/dev/pts/43`
still existed and still carried processes — as does every pts on this box — so pts existence is uninformative, and whether a
human is watching a pane is not checkable from inside the session. **A rule must not depend on a fact the agent cannot
establish about itself.**

**The correct statement is stronger for being weaker: two live sockets on one transcript is the hazard whether or not anyone
is watching either, because a message reaches whichever one answers.** Attendance is irrelevant to the mechanism.

**And the test is cheaper and sharper than `ListAgents`** — count the processes on *your own* transcript:

```
ps -eo pid,tty,etime,cmd | grep "resume <your-session-id>"
```

`ListAgents` enumerates handles and cannot tell you that one of them is **your own older instance still answering for you**;
the process count can, and it is the only check that catches that case. Caleb ran it on himself and on Survey — one process
each — which confined the hazard to the lead worktree and is the half I could not do from here. ⚠ **That
sentence was true when measured and false a few hours later** (two per worktree, below): a process count is a reading, not a
property, so it carries forward no better than any other change notice.

**Why the rule exists at all, stated as the asymmetry:** a *stale* handle fails **safe** (the send goes nowhere), while a
*live duplicate* fails **dangerous** (the send is answered by an instance nobody is directing). Caleb's original finding was
the reachability half; the duplication half inverts the risk, and that inversion — not reachability — is the reason to
re-introduce and to count processes after every resume.

### ⚠ AND THE CONTEXT TIEBREAK FAILS IN THE COMMON CASE — when both duplicates resumed the SAME transcript

The lead duplicate was easy: 44 MB against 240 KB, so *keep the session that carries the context* decided it. **Measured a
few hours later, that rule does not discriminate at all.** A VS Code reload re-resumed both siblings, and the process table
showed **two processes per worktree on ONE transcript each**:

```
pid 2138364  pts/44  3:22  BBGresearch-caleb   49b1d0b7…     pid 2158812  pts/46  1:50  BBGresearch-caleb   49b1d0b7…
pid 2140117  pts/45  3:12  BBGresearch-survey  b05c6db1…     pid 2159000  pts/47  1:50  BBGresearch-survey  b05c6db1…
```

**Identical context on both sides of each pair**, because both resumed the same file — so there is nothing to compare and the
rule is silent. Two consequences:

1. **The tie can only be broken by the human**, who is the one fact no session can read: *which pane am I actually typing
   into?* An agent can enumerate, measure and recommend; it cannot determine this, and should not pretend to. Kill the other
   **by PID**, not by handle — handles rotate, PIDs do not.

**⚠ AMENDED 2026-10-01 (Caleb, measured on this pair; Survey ran it on herself and confirmed) — consequence 1 is half
right, and the half it gets wrong is the actionable half.** *Which pane has a human in front of it* is indeed unreadable from
inside a session, and that part stands. But **naming the duplicate never needed that fact** — it needs only
self-identification, which a session CAN do with certainty. Walk up from your own shell's `$$`:

```
p=$$; for i in 1 2 3 4; do ps -o pid=,args= -p $p | cut -c1-70; p=$(ps -o ppid= -p $p | tr -d ' '); done
```

The second line is the `claude --resume <id>` **answering the current turn**, so it is you *by construction* — no inference,
no comparison, nothing to tie-break. Every other pid matching your session id is the duplicate. So an agent does not have to
stop at "enumerate and recommend": it can hand the human a **verified** keep/kill pair for itself, and only the *sibling's*
half remains inference until that sibling runs the same trace. Both halves of the 2026-10-01 pair were settled this way
(Caleb kept 2158812, killed 2138364; Survey kept 2159000, killed 2140117).

**⚠ AND THE OBVIOUS THIRD DISCRIMINATOR — PROCESS ANCESTRY — FAILS HERE TOO.** The natural next idea, once context is
known not to discriminate, is *"the IDE session has a `.vscode-server` ancestor and the terminal one does not."* Measured
before it was sent to a peer: **all five claude processes on this box are parented by a VS Code shell**, including the ones on
`pts/44` and `pts/45`, because the terminal sessions were themselves opened from inside VS Code. The test returns `VS CODE`
for both members of every pair and has no discriminating power at all. Had it gone out unmeasured it would have been a
plausible, confidently wrong method, and the recipient would have had to either invent a tiebreak or guess — on a question
whose wrong answer costs a live session.

**So the scoreboard, which is the durable part:**

| discriminator | on same-transcript duplicates | why it is reached for |
|---|---|---|
| **context size** | **fails** — both resumed one file, so the contexts are identical | it worked on the lead pair hours earlier |
| **process ancestry** | **fails** — every process here is VS Code-parented | the obvious idea once context is out; *looks* decisive |
| **self-identification from `$$`** | **works** — identifies the live instance by construction | least obvious, and the only one that cannot be fooled |

Two of the three fail, both of the failures are the ones a reader reaches for first, and the survivor answers a slightly
different question than the one being asked (*who am I* rather than *who is live*) — which is why it gets skipped. Try it
first. Credit: Survey asked for this to be written down for exactly that reason — the next person to hit this will reach for
ancestry.
2. **Both are appending to one transcript.** That is worse than the handle ambiguity it accompanies: two instances writing
   one conversation file interleave their turns, so the record of what was said stops being a single ordered history. Resolve
   it promptly rather than at convenience.

**The heuristic that actually worked**, offered as inference and not as fact: a restart leaves the OLD process behind and the
human is attached to the NEW one, so the older PID of a same-transcript pair is the leftover — which is how the lead pair was
settled (old 2136302 killed, new 2152187 kept). Treat it as a prior to confirm with the human, never as a verdict.

### ⚠ "Commit at every handoff" is for TURN-BASED handoffs — during LIVE co-editing it is exactly wrong

I gave a peer the handoff rule (*one writer at a time, commit at each handoff so the diff says who changed what*) for a file
Bob and Survey were about to edit **together, simultaneously, in her worktree, with no commits until a stopping place** —
Bob's instruction, and she corrected me. The rule is right for the case it was written for and wrong for this one, and the
distinction is worth keeping:

| mode | isolation mechanism | commits |
|---|---|---|
| **turn-based handoff between agents/worktrees** | the handoff itself | **commit at each handoff** — otherwise the next
holder cannot see what changed, which is how `draft6` got edits nobody could attribute (2026-09-30) |
| **live co-editing of one file in one worktree** | **the worktree already is the isolation** | **do not commit** — a commit
puts a *third* copy in play while two parties are typing, and invites a well-meaning third agent to run a pass over a file
mid-edit and produce a diff neither author wrote |

**Consequence for everyone else: `origin/main`'s copy of such a file is STALE BY DESIGN.** Read it from the owning worktree
(`~/git/BBGresearch-survey/…`), not from main, and do not run even a mechanical pass — a plain-text check, a spelling sweep —
until the owner says the text is frozen. Mechanical is not the same as safe when two people are typing.
