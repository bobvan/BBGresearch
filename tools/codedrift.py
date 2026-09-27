#!/usr/bin/env python3
"""Find tools on a lab host that do not match the committed repo.

WHY THIS EXISTS.  Bugs get found at the bench, so they get fixed at the bench -- on
whichever host was in front of you.  That fix then exists in exactly one place and
travels with nothing.  Survey tripped on this 2026-09-20: code fixed on NewHat, the
card and the work moved to MadHat, and the old version was still there.

The instinct is "stop fixing on lab hosts".  That fails, because the bench is where
the bug manifests and a rule that forbids the only place you can reproduce it will
be broken under pressure.  So: allow the bench fix, DETECT the divergence.

Three states are reported, and the third is the one nobody looks for:

  DRIFT    host file differs from the committed version  -> a fix that never landed,
           or a stale host that never got an update.  Direction is not knowable from
           hashes alone, so it says WHICH and lets a human read the diff.
  MISSING  committed tool is absent on the host          -> host never got it
  SHADOW   host has a file under a tool's FORMER name      -> the fossil case: renames
           do not delete the old copy, so the host keeps a findable, plausible,
           guard-less version.  This is the one nobody looks for.
  LIBRARY  untracked, but OTHER SCRIPTS IMPORT IT -> a de-facto dependency with no
           history, no review, and no way to tell which host has which version.
  scratch  untracked and imported by nothing -- counted, not listed.  A bench
           accumulates hundreds of one-off scripts and listing them buries the
           lines that matter.

  The LIBRARY class was added after this tool MISSED a real hazard: MadHat carried an
  `rtldirect.py` from 2026-09-16 that cancels from the libusb callback -- the version
  that wedged a dongle above 2^19 samples -- fixed that morning elsewhere and imported
  by six scripts.  The first version of this tool counted it among 190 "scratch"
  files and printed nothing.  Survey found it by reading code.  Suppressing noise
  suppressed the signal, so the discriminator is now "does anything import it".

Compares by CONTENT against `git show <ref>:<path>`, NOT the working tree, so a dirty
checkout on gt cannot mask a divergence on the host.

THE HIVE HAS SEVERAL BRANCHES AND "IS THIS TRACKED" HAS ONE ANSWER PER BRANCH.  Branches are
DISCOVERED at run time (see _branches): the per-agent model was retired 2026-09-26, so naming them
would report false DRIFT the moment one is deleted.  Historically main, caleb and
survey share one .git and carry 11, 37 and 18 tracked .py files respectively.  The first
version of this tool compared against HEAD alone, so every file a sibling tracks on its
own branch read as untracked -- it reported nanovna.py and rtldirect.py as unversioned
LIBRARY when both are tracked on `caleb`, and Caleb rightly called the noise out.  A gate
that cries wolf gets ignored, which is how the phcout fossil survived in the first place.

A THIRD MISS, and the same shape again: the host has TWO rtldirect.py -- the fixed one in
~/tools/ and the stale one in ~/ -- and keying by BASENAME let the good copy mask the bad.
The tool reported "ok" for the exact file that would have been imported, because ~/ comes
first on sys.path.  Same name in two directories is two files, and aggregating them is
the same error as suppressing 190 scratch scripts or asking one branch about three.

So: check every hive branch, match on CONTENT, key by FULL PATH, and say WHICH branch a
file agrees with.
Flagging on tracked-ness asks the wrong question; flagging on content asks the right one
and still catches the case that matters -- MadHat's ~/rtldirect.py differs from every
branch's version and is the pre-fix code that wedges a dongle above 2^19 samples.
"""
import hashlib, subprocess, sys

class _NoRun:
    """A failed-command stand-in: returncode 1, empty output. Never None, never a raise."""
    returncode, stdout, stderr = 1, "", ""


def sh(*a, **k):
    """Run a command; a MISSING BINARY is a failure like any other, not an exception.

    ⚠ 2026-09-26: the branch-discovery fix below replaced a hardcoded branch tuple with
    `git for-each-ref`, and that turned a graceful degradation into a CRASH on any host
    without git -- FileNotFoundError, not a non-zero return, so the `or ("main",)` fallback
    never ran. Caught within minutes of installing it on a host that was about to ship.
    Correct end state, dangerous interval: the fix was right where git exists and strictly
    worse where it does not.
    """
    try:
        return subprocess.run(a, capture_output=True, text=True, **k)
    except (FileNotFoundError, PermissionError, OSError):
        return _NoRun()

# BRANCHES ARE DISCOVERED, NOT NAMED.  This was ("main", "caleb", "survey") -- the per-agent
# branch model, retired 2026-09-26 when identity moved to $PWD alone and `caleb`/`survey` were
# deleted.  A hardcoded branch list then FAILS SILENTLY IN THE WRONG DIRECTION: `git ls-files
# --with-tree=caleb` returns non-zero, the loop `continue`s, that branch contributes no hashes,
# and a host file that is byte-identical to main is reported as DRIFT because it matches fewer
# branches than expected.  A tool whose job is "is this tracked" answering "no" for tracked
# files is worse than the tool not existing.
#
# Under branch-per-unit-of-work the set is not knowable in advance, so enumerate what EXISTS.
def _branches():
    """Every local and remote branch, main first, deduplicated by name."""
    r = sh("git", "for-each-ref", "--format=%(refname:short)",
           "refs/heads", "refs/remotes/origin")
    names, seen = [], set()
    for n in r.stdout.split():
        n = n[len("origin/"):] if n.startswith("origin/") else n
        if n in ("HEAD",) or n in seen:
            continue
        seen.add(n); names.append(n)
    if "main" in names:
        names.remove("main"); names.insert(0, "main")
    return tuple(names) or ("main",)

def committed(ref, path):
    r = sh("git", "show", f"{ref}:{path}")
    return None if r.returncode else r.stdout

def branch_versions():
    """basename -> {branch: md5(content)} across every hive branch."""
    out = {}
    for br in _branches():
        listing = sh("git", "ls-files", "--with-tree=" + br)
        if listing.returncode:
            continue
        for path in listing.stdout.split():
            if not path.endswith(".py"):
                continue
            body = committed(br, path)
            if body is None:
                continue
            out.setdefault(path.split("/")[-1], {})[br] = \
                hashlib.md5(body.encode()).hexdigest()
    return out

def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "madhat.local"
    ref  = sys.argv[2] if len(sys.argv) > 2 else "HEAD"
    hostdir = sys.argv[3] if len(sys.argv) > 3 else "/home/bob"

    vers = branch_versions()
    r = sh("ssh", "-o", "ConnectTimeout=10", host,
           f"cd {hostdir} 2>/dev/null && md5sum *.py tools/*.py 2>/dev/null")
    if r.returncode and not r.stdout:
        sys.exit(f"cannot reach {host}: {r.stderr.strip()[:120]}")
    onhost = {}
    for line in r.stdout.splitlines():
        h, _, name = line.partition("  ")
        onhost[name.strip()] = h.strip()          # FULL PATH -- never collapse by name

    imp = sh("ssh", "-o", "ConnectTimeout=10", host,
             f"cd {hostdir} 2>/dev/null && grep -ho '^\\s*\\(import\\|from\\) [A-Za-z_][A-Za-z0-9_]*' *.py 2>/dev/null "
             f"| awk '{{print $2}}' | sort -u")
    imported = {m.strip() + ".py" for m in imp.stdout.split() if m.strip()}

    ALIASES = {"phcout.py": "sdpout.py", "extsee.py": "sdpin.py"}
    drift, shadow, library, missing, untracked, ok = [], [], [], [], [], []

    for path, h in sorted(onhost.items()):
        base = path.split("/")[-1]
        known = vers.get(base)
        if base in ALIASES:
            shadow.append(f"{path} (superseded by {ALIASES[base]})")
        elif known is None:
            (library if base in imported else untracked).append(path)
        elif h in known.values():
            ok.append(path)
        else:
            drift.append(f"{path} (differs from {','.join(sorted(known))})")

    # MISSING is only meaningful for the SHARED tools on main.  A file tracked on a
    # sibling's branch is not expected on every host, and listing those buried the
    # signal under twenty lines of another agent's private tooling.
    main_only = {b for b, v in vers.items() if "main" in v}
    for base in sorted(main_only):
        if not any(p.split("/")[-1] == base for p in onhost):
            missing.append(base)

    brs = _branches()
    print(f"host {host}  vs {len(brs)} discovered branches: {'/'.join(brs)}")
    for label, items in (("DRIFT  ", drift), ("SHADOW ", shadow),
                         ("LIBRARY", library), ("MISSING", missing)):
        for i in sorted(items):
            print(f"  {label} {i}")
    print(f"  ok: {len(ok)} match a hive branch, "
          f"{len(untracked)} untracked scratch scripts (not listed)")
    return 1 if (drift or shadow or library) else 0

if __name__ == "__main__":
    sys.exit(main())
