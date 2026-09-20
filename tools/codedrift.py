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

Compares against `git show <ref>:<path>`, NOT the working tree, so a dirty checkout
on gt cannot mask a divergence on the host.
"""
import hashlib, subprocess, sys

def sh(*a, **k):
    return subprocess.run(a, capture_output=True, text=True, **k)

def committed(ref, path):
    r = sh("git", "show", f"{ref}:{path}")
    return None if r.returncode else r.stdout

def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "madhat.local"
    ref  = sys.argv[2] if len(sys.argv) > 2 else "HEAD"
    hostdir = sys.argv[3] if len(sys.argv) > 3 else "/home/bob"

    tracked = [p for p in sh("git", "ls-files", "tools").stdout.split()
               if p.endswith(".py")]
    # Hash every .py the host has in the deploy dir, so UNTRACKED is visible too.
    r = sh("ssh", "-o", "ConnectTimeout=10", host,
           f"cd {hostdir} 2>/dev/null && md5sum *.py tools/*.py 2>/dev/null")
    if r.returncode and not r.stdout:
        sys.exit(f"cannot reach {host}: {r.stderr.strip()[:120]}")
    onhost = {}
    for line in r.stdout.splitlines():
        h, _, name = line.partition("  ")
        onhost[name.strip().split("/")[-1]] = h.strip()

    # Renames leave the old file on every host that ever had it.  sdpout.py was
    # phcout.py (5195121) and sdpin.py was extsee.py -- and phcout.py predates ALL
    # THREE comb-arming guards, so a host that still has it can arm 64 kHz silently.
    ALIASES = {"phcout.py": "sdpout.py", "extsee.py": "sdpin.py"}
    drift, missing, untracked, ok = [], [], [], []
    seen = set()
    for path in tracked:
        base = path.split("/")[-1]
        seen.add(base)
        body = committed(ref, path)
        if body is None:
            continue
        want = hashlib.md5(body.encode()).hexdigest()
        have = onhost.get(base)
        if have is None:
            missing.append(base)
        elif have != want:
            drift.append(base)
        else:
            ok.append(base)
    # Which untracked files are imported by something?  Those are libraries.
    imp = sh("ssh", "-o", "ConnectTimeout=10", host,
             f"cd {hostdir} 2>/dev/null && grep -ho '^\\s*\\(import\\|from\\) [A-Za-z_][A-Za-z0-9_]*' *.py 2>/dev/null "
             f"| awk '{{print $2}}' | sort -u")
    imported = {m.strip() + ".py" for m in imp.stdout.split() if m.strip()}
    library, shadow = [], []
    for base in onhost:
        if base in seen:
            continue
        if base in ALIASES:
            shadow.append(f"{base} (superseded by {ALIASES[base]})")
        elif base in imported:
            library.append(base)
        else:
            untracked.append(base)

    print(f"host {host}  vs  {ref}  ({sh('git','rev-parse','--short',ref).stdout.strip()})")
    for label, items in (("DRIFT  ", drift), ("SHADOW ", shadow),
                         ("LIBRARY", library), ("MISSING", missing)):
        for i in sorted(items):
            print(f"  {label} {i}")
    print(f"  ok: {len(ok)} matched, {len(untracked)} untracked scratch scripts (not listed)")
    return 1 if (drift or shadow or library) else 0

if __name__ == "__main__":
    sys.exit(main())
