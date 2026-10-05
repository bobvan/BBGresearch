#!/usr/bin/env python3
"""phcguard -- refuse to WRITE a PHC on a host that has declared it off-limits.

A host declares it with an UNTRACKED marker file (per-host configuration never lives in the repo):
    /etc/bbg/phc-off-limits          or          ~/.config/bbg/phc-off-limits
whose first line is the reason, e.g. "TimeHat i226 belongs to PePPAR-Fix; pins kept as evidence (2026-10-05)".
Every tool that arms, releases, timestamps, steps or steers a PHC calls `require_writable(dev)` BEFORE opening it.
Read-only use (clock_gettime, pin listing via sysfs) is not guarded.

Why a marker and not a hostname: a hostname baked into shared tools is a claim about one host that outlives the
arrangement; the marker is set and removed on the host by whoever owns the arrangement, and the reason travels with it.
Origin: TimeHat, 2026-10-05 -- PePPAR-Fix lent the host for dongle work with the i226 off-limits; Caleb guarded
require_signals by hostname, and the standalone sdp* tools were still unguarded.

    python3 phcguard.py --selftest
"""
import os, sys

MARKERS = ("/etc/bbg/phc-off-limits", os.path.expanduser("~/.config/bbg/phc-off-limits"))


class PHCOffLimits(SystemExit):
    pass


def off_limits_reason(markers=None):
    for m in (MARKERS if markers is None else markers):
        try:
            with open(m) as f:
                return f"{m}: {(f.readline().strip() or '(no reason given)')}"
        except FileNotFoundError:
            continue
        except OSError as e:
            return f"{m}: unreadable ({e}) -- treated as off-limits"
    return None


def require_writable(dev="/dev/ptp0", tool=None, markers=None):
    r = off_limits_reason(markers)
    if r:
        raise PHCOffLimits(f"REFUSING: {tool or os.path.basename(sys.argv[0])} would write {dev}, and this host has "
                           f"declared its PHC off-limits -- {r}. Nothing was opened. Ask the owner named there.")


def _selftest():
    import tempfile
    d = tempfile.mkdtemp(); m = os.path.join(d, "phc-off-limits")
    require_writable("/dev/ptp0", "t", markers=(m,))                     # no marker: silent
    open(m, "w").write("TimeHat i226 belongs to PePPAR-Fix\n")
    try:
        require_writable("/dev/ptp0", "t", markers=(m,)); raise AssertionError("did not fire")
    except PHCOffLimits as e:
        assert "PePPAR-Fix" in str(e) and "Nothing was opened" in str(e)
    print("selftest OK -- silent without a marker, refuses with the owner's reason when one exists")


if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest()
    else: print(off_limits_reason() or "PHC writable on this host (no marker)")
