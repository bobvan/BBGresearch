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


# --- pins that must never be OUTPUTS on a given card (Hardy, 2026-12-03) --------------------------------------------
# LonSky's London i210 (clock_name 98b78523d913) has SDP1 and SDP2 SOLDER-BRIDGED and carrying the GNSS receiver's
# PPS OUTPUT into both. Any PEROUT on either pin is output-against-output contention, and the tools' MadHat default
# (establish(comb_pin=(1, 1))) would do exactly that. Declared per host in an UNTRACKED marker, like the off-limits
# marker above, but bound to the CARD (its PHC clock_name), so the rule follows the card if it moves and does not fire
# on another card in the same host:
#     /etc/bbg/sdp-no-output   or   ~/.config/bbg/sdp-no-output
#     <clock_name> <pin> [<pin> ...] -- <reason>
#     98b78523d913 1 2 -- SDP1+SDP2 bridged, GNSS PPS in; never drive (Hardy 2026-12-03)
# The marker MUST stay world-readable (0644): establish() runs as the user, and an UNREADABLE marker forbids EVERY
# pin (fail-safe, kept on purpose), so a root-only marker makes every run refuse, including the compliant pins.
NO_OUTPUT_MARKERS = ("/etc/bbg/sdp-no-output", os.path.expanduser("~/.config/bbg/sdp-no-output"))


class PinNoOutput(SystemExit):
    pass


def clock_name(dev):
    try:
        with open(f"/sys/class/ptp/{os.path.basename(dev)}/clock_name") as f:
            return f.read().strip()
    except OSError:
        return None


def no_output_pins(cname, markers=None):
    """{pin: reason} declared for the card whose clock_name is cname. An unreadable marker forbids every pin."""
    out = {}
    for m in (NO_OUTPUT_MARKERS if markers is None else markers):
        try:
            lines = open(m).read().splitlines()
        except FileNotFoundError:
            continue
        except OSError as e:
            return {p: f"{m}: unreadable ({e})" for p in range(4)}
        for ln in lines:
            body, _, why = ln.partition("--")
            f = body.split()
            if len(f) < 2 or f[0].startswith("#") or f[0] != cname:
                continue
            for x in f[1:]:
                out[int(x)] = f"{m}: {why.strip() or '(no reason given)'}"
    return out


def require_output_allowed(dev, pins, tool=None, markers=None, cname=None):
    """Raise BEFORE anything is opened or released if any of `pins` is declared no-output for this card."""
    cname = clock_name(dev) if cname is None else cname
    bad = {p: r for p, r in no_output_pins(cname, markers).items() if p in set(pins)}
    if bad:
        raise PinNoOutput(f"REFUSING: {tool or os.path.basename(sys.argv[0])} would make "
                          + ", ".join(f"SDP{p}" for p in sorted(bad)) + f" an OUTPUT on {dev} (card {cname}), "
                          "declared no-output -- " + "; ".join(sorted(set(bad.values())))
                          + ". Nothing was touched.")


def _selftest():
    import tempfile
    d = tempfile.mkdtemp(); m = os.path.join(d, "phc-off-limits")
    require_writable("/dev/ptp0", "t", markers=(m,))                     # no marker: silent
    open(m, "w").write("TimeHat i226 belongs to PePPAR-Fix\n")
    try:
        require_writable("/dev/ptp0", "t", markers=(m,)); raise AssertionError("did not fire")
    except PHCOffLimits as e:
        assert "PePPAR-Fix" in str(e) and "Nothing was opened" in str(e)
    n = os.path.join(d, "sdp-no-output")
    require_output_allowed("/dev/ptp0", [1], "t", markers=(n,), cname="98b78523d913")    # no marker: silent
    open(n, "w").write("# comment\n98b78523d913 1 2 -- SDP1+SDP2 bridged, GNSS PPS in\n")
    require_output_allowed("/dev/ptp0", [0, 3], "t", markers=(n,), cname="98b78523d913")  # COMPLIANT map passes
    require_output_allowed("/dev/ptp0", [1, 2], "t", markers=(n,), cname="0000aaaabbbb")  # another card: silent
    for pins in ([1], [2], [0, 1], [3, 2]):
        try:
            require_output_allowed("/dev/ptp0", pins, "t", markers=(n,), cname="98b78523d913")
            raise AssertionError(f"did not fire for {pins}")
        except PinNoOutput as e:
            assert "bridged" in str(e) and "Nothing was touched" in str(e)
    print("selftest OK -- silent without a marker, refuses with the owner's reason when one exists; "
          "no-output pins refused (1, 2, mixed), compliant pins 0/3 and other cards pass")


if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest()
    else: print(off_limits_reason() or "PHC writable on this host (no marker)")
