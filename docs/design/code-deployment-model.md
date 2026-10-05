# Code deployment: hosts get production code by checkout from a bare repo on gt

**Bob, 2026-10-05 (decision pending his yes on the four changes below).** *"Hosts should get their production code by
repo checkout. I have no problem using hosts for development and testing, but when it's working well we commit it to the
host-local repo and push it to gt. From there we pull to other hosts or push to GitHub."* Starting point, at Bob's
request: how PePPAR-Fix runs it, consulted 2026-10-05 and answered **as measured**, not as documented.

## 1 · Where we are, measured 2026-10-05 09:30Z

Neither MadHat nor NewHat has a git repository. `~/tools` on each is a **plain directory of hand-copied files** (137 and 118
files). Three tools checked against gt were in **three-way drift**: `bbgld.py` on both hosts is the retired skeleton;
`nightscan.py` on both hosts is *newer* than gt (Survey's grid-anchor fix, committed on `docs/run6`, pushed after);
`require_signals.py` is gt's on MadHat and an older copy on NewHat. The agent-coordination plan's "one shared repo per lab
host" was written on 2026-09-24 and has never been true of these hosts. `tools/codedrift.py` compares by content and is
the only reason any of this was visible.

## 2 · PePPAR-Fix's model, and what it taught by failing

Bare `~/git/PePPAR-Fix.git` on gt, reached as `bob@gt:git/PePPAR-Fix.git` over plain ssh; the dev tree's `origin` is that
local path and a second remote `github` is GitHub; a **`post-receive` hook on the bare forwards every push to GitHub,
forward-only and additive** (a `--mirror` version once silently deleted four branches from GitHub — never mirror). Lab
hosts `git pull` **on demand, never automatically** — defended, rightly, as protecting a known-good control arm during a
measurement campaign.

Four things measured broken, each of which our design must not inherit:

| their failure, measured | mechanism | our fix |
|---|---|---|
| MadHat **52 commits / 3 months behind**; TimeHat parked on a feature branch 6 weeks | on-demand pull with **no detection** becomes never | content-based drift report on every host, run from gt, comparing to **GitHub and a known-good hash, not only the bare** (below) |
| their dev tree holds **22 commits never pushed to the bare**, so a host measuring itself against the bare reads "0 behind" | a drift check against a stale reference is reassuring and wrong | the same: compare to three places; the bare is a hop, not the truth |
| **no production/development distinction** — the checkout that runs an overnight is the one being edited | edits-in-place encouraged for debugging speed | **two checkouts per host**: `~/bbg/prod` (a tag, services point here, never edited) and `~/bbg/dev` (any branch, edited freely); promotion is `git checkout <tag>` in prod |
| **seven versions of one tracked per-host config** (`config/madhat.toml` + six hand-made `.bak-*`), and a config still naming a device that moved in June | a tracked file that must differ per host makes every change a local edit, so `cp` with a suffix is the defensive move | **per-host configuration leaves the tracked tree**: a tracked template + an untracked host answer file (`/etc/bbg/host.toml`, `~/.radios.local.json` already is one); nothing tracked is ever edited on a host |
| a GitHub-side squash merge never reached the bare; the next push was rooted on a parent GitHub lacked; a canary died on a flag that existed on GitHub and nowhere else | gt pushes to GitHub and never pulls; the hop's direction was undocumented | **gt is the only place that merges.** No GitHub-side merges, ever — we are one GitHub identity and cannot approve PRs there anyway (`agent-coordination.md`). Direction of every hop written down: host → bare → (hook) GitHub; GitHub never flows back |
| three untracked copies of the repo on one host; 896 MB of strays found months later | `scp`/`rsync` of tracked files | **hard rule: never `scp`/`rsync` anything tracked.** If you want to, the workflow is broken — commit, push, pull. This weekend's hand-pushes of `require_signals.py`, `nightscan.py`, `radios.json`, `servosup.sh` were each this rule being broken, and `codedrift` caught two |

## 3 · The BBGresearch model

```
gt      ~/git/BBGresearch            dev worktrees (lead / caleb / survey), as now; remote origin = GitHub
gt      ~/git/BBGresearch.git        BARE hub, NEW; post-receive forwards to GitHub forward-only (PePPAR-Fix's hook)
host    ~/bbg/prod                   clone of the bare, checked out at a TAG; systemd units point here; never edited
host    ~/bbg/dev                    clone of the bare, any branch; edited and tested on the host; commit here, push to the bare
host    ~/tools                      SYMLINK -> ~/bbg/prod/tools during migration, then retired
host    /etc/bbg/host.toml           UNTRACKED per-host answers: radios present, serials, serial ports, antenna/leg, pads, site label
```

- **Promote** = on gt, tag a tested commit (`deploy/2026-10-05a`), push the tag to the bare; on each host `git -C ~/bbg/prod fetch && git checkout deploy/2026-10-05a`, then `systemctl restart bbgld`. `git describe` in prod *is* the version, stamped into every capture sidecar and every bbgld log line.
- **Develop on a host** = in `~/bbg/dev`, a topic branch; commit there; `git push origin <branch>` to the bare; the lead or branch lead merges **on gt**; the hook forwards. The host's prod is untouched until promotion — so an overnight run and a live experiment on the same host never share a checkout.
- **Drift report** = `tools/codedrift.py` grows a mode that, for each host, prints prod's `git describe`, dev's branch and dirty state, and a **content hash of prod's `tools/` against GitHub's tag** — three references, because the bare can be stale too.
- **Pull is on demand** (PePPAR-Fix's one defended choice, kept): a control arm is never updated under a running campaign. The drift report is what keeps on-demand from becoming never.
- **Per-host config**: `tools/radios.json` stays the shared *vocabulary*; `~/.radios.local.json` (already untracked, `radiolock.LOCAL_MAP`) is the model for every other host-specific fact. `ts2phc.conf`, `chrony.conf` and the bbgld schedule are generated from tracked templates plus the answer file, or kept untracked under `/etc/bbg/` — never a tracked `config/<host>.*` edited in place.

## 4 · Migration, one host at a time, no run live — correct end state, dangerous interval

1. Create the bare on gt; install the forward-only hook; push `main` and tags.
2. On the host: clone prod at a tag and dev at `main`; **compare `~/tools` to prod's `tools/` by content** and commit anything newer from the host into a branch first (the hosts hold Survey's and Caleb's live fixes — nothing is lost by construction only if this step happens before the swap).
3. Swap `~/tools` → symlink to `~/bbg/prod/tools` atomically (`ln -sfn` via a temp name + `mv`), with no capture or servo process started from the old path; `servosup.sh`'s `python3 /home/bob/tools/tm2servo.py` keeps working through the symlink until the systemd units replace it.
4. Drift report green on three references before the host is declared migrated.

## Confidence

The current-state figures are **measured** (2026-10-05). PePPAR-Fix's failures are **their measurements**, relayed. The
model is a **proposal** for Bob's yes; the four changes from their model are the lead's, each tied to a measured failure.


## 5 · Amendments, 2026-10-05 (Bob; PePPAR-Fix's second answer)

**`src/` and `tools/`, not a symlink (Bob).** The repo carries two trees with different contracts. **`src/`** is the
production code — bbgld, the bbgad arm daemons, the KF, the radio worker, and the libraries they import (today's
`bbgkf`, the PHC/servo half of `tm2servo`, `rtldirect`, `radiolock`, the registry). It is what a BBG clock runs, the path
from this research phase to a network of real clocks. **`tools/`** is research code: measurement scripts, analyses,
one-off bench tools. **Dependency rule: `tools/` may import from `src/`; `src/` never imports from `tools/`** — that is
what keeps production promotable on its own. A host runs `src/` from its `prod` checkout as systemd services; when it is
not running production — or when a radio is released from bbgld with `bbgldctl release` — its hardware is available to
`tools/` code run from the `dev` checkout. The `~/tools` symlink was a migration device only and is dropped from the plan.
Moving a module from `tools/` to `src/` is a promotion with a selftest, not a copy.

**From PePPAR-Fix (their units exist in their repo but are installed on neither of their lab hosts; what runs is a
cron supervisor launching a command string from a JSON file, with no record of which code produced a run):**
- **Moving prod to a new tag and restarting are separate, deliberate steps.** A restart is a *timing event* (the clock
  re-acquires; bbgld's checkpoint shortens it but does not remove it), so it is scheduled against captures, never
  triggered by a deploy — and the pair "prod moved X→Y; bbgld restarted at T" is logged, so a discontinuity can be
  attributed to a code change later.
- **Every service records its provenance at start** (`git describe --always --dirty` of prod) into its log and into every
  capture sidecar — provenance from birth, not stamped at analysis.
- **One layer owns liveness.** systemd `Restart=` *or* an application relaunch loop, not both; bbgld's own reopen/backoff
  is per *radio worker*, inside the process, and systemd owns the process.
- **Enforce the never-scp rule with a check, not exhortation:** a stray-copy guard (any tracked filename found outside the
  two checkouts on a host) runs in the drift report and in each service's start. Their guard: `scripts/provision_lab_host.sh`.


## 6 · The "never scp" rule, with its exceptions (Bob asked, 2026-10-05)

**The rule: never `scp`/`rsync` a TRACKED file onto a host.** Code and tracked configuration reach a host only by
`git pull`/`checkout` from the hub; a change made on a host is made in its `dev` checkout and committed there. Exceptions,
because the rule is about provenance, not about the command:
- **Data moves by scp/rsync freely** — captures, archives, logs, plots — with sha256 on both sides before a source copy is
  deleted (retention plan). Data is not tracked; provenance lives in its sidecar.
- **Untracked host-local configuration** (`/etc/bbg/host.toml`, `~/.radios.local.json`, keys, certificates) is placed by
  hand or by the provisioning script; it never enters the repo (positions, credentials — the NEVER rows).
- **Bootstrap:** before a host has its checkouts, copying is how it gets them; the migration step compares by content first.
- **Emergency on a host with no network to the hub:** edit in `~/bbg/dev`, commit there, push when the hub is reachable —
  still never a copy into `prod`.
Enforced by the stray-copy guard (a tracked filename found outside the two checkouts), not by memory.

## 7 · Status 2026-10-05: the hub exists, STAGED

`~/git/BBGresearch.git` (bare) created on gt, populated with every branch and tag; `main` equals GitHub's. It is
**downstream of GitHub for now**: the lead pushes to it as remote `hub`; hosts will clone and pull from it and push topic
branches to it; merges happen on gt. The forward-only `post-receive` to GitHub, and moving the worktrees' `origin` to the
hub, wait on Bob's yes — the interval in which agents push to GitHub directly AND a hub exists is the dangerous one, so it
is kept short and the hub's `description` says which mode it is in. First clone target: TimeHat, pending PePPAR-Fix's
confirmation that the host is free.
