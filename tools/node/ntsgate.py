#!/usr/bin/env python3
"""Bound the system clock's GROSS error from raw ntpq per-peer offsets.

WHY THIS EXISTS. `bbg-startup` gated on timedatectl's `System clock synchronized: yes`
and waited 251 s in one run and >370 s in another (a mid-startup `CLOCK: time stepped`
reset ntpd's filters and restarted the wait). That flag is ntpd's confidence in
SUB-MILLISECOND DISCIPLINE. The gate's actual job is much weaker and much more urgent:
"my clock is not 15 days -- or even whole seconds -- wrong, so it is safe to write the
RTC and to authorize ONE PHC step." That is available in seconds from raw offsets.

Formulation supplied by the homelab's ntp agent, 2026-09-30, adopted verbatim in shape:
  candidates = reach != 0 and 1 <= stratum <= 15      # iburst makes reach!=0 in ~10 s
  candidates = drop delay > 3 * median(delay)         # trim on UNCERTAINTY, not opinion
  m          = median(offset)                         # one liar cannot drag a median
  agree      = |offset - m| <= eps_ms
  PASS iff len(agree) >= k

⚠ READ THE RETURN VALUE CORRECTLY. **PASS does NOT mean "my clock is right." It means
"I now have a TRUSTWORTHY ESTIMATE of how wrong my clock is."** That estimate is `m`.
A host 15 days off whose peers all agree about it PASSES -- correctly, because the
measurement is sound -- and it is the CALLER's policy that must then refuse to proceed.
Conflating the two would turn this into a gate that waves through the exact bug it was
written for.

⚠ THE STEP MAGNITUDE IS `m`, NEVER `eps_ms`. eps is the agreement window.

⚠ eps IS GENEROUS ON PURPOSE. To rule out gross error, 50-500 ms all work and pass in
seconds. Precision must come from the servo's steady state, not from this one-shot; that
separation is what removes the multi-minute wait. Do not "improve" this by tightening eps.
"""
import statistics as _st
import subprocess
import sys

DEFAULT_K = 4        # >=3 outvotes one falseticker; 4 for margin
DEFAULT_EPS_MS = 50.0


def _is_local(addr):
    """RFC1918 / loopback. A metro-wide spoof can walk a whole LAN set together, so the
    candidate set must contain at least one NON-local authenticated source."""
    if addr.startswith(("127.", "10.", "192.168.")):
        return True
    if addr.startswith("172."):
        try:
            return 16 <= int(addr.split(".")[1]) <= 31
        except (IndexError, ValueError):
            return False
    return False


def parse_ntpq(text):
    """Rows from `ntpq -pn`. In ntpsec the `t` column is NUMERIC (remaining NTS cookies)
    for an NTS-protected association and 'u' for plain unicast -- which is how we tell an
    authenticated peer from an unauthenticated one without a second command."""
    rows = []
    for line in text.splitlines():
        if not line or line.startswith(("remote", "=", " remote")):
            continue
        f = line.split()
        if len(f) < 10:
            continue
        addr = f[0].lstrip("*+-o#x. ")
        if not addr or addr[0].isalpha() and "." not in addr:
            continue
        try:
            stratum = int(f[2]); reach = int(f[6])
            delay = float(f[7]); offset = float(f[8])
        except ValueError:
            continue
        rows.append({"addr": addr, "stratum": stratum, "reach": reach,
                     "delay": delay, "offset": offset,
                     "nts": f[3].isdigit(), "local": _is_local(addr)})
    return rows


def evaluate(rows, k=DEFAULT_K, eps_ms=DEFAULT_EPS_MS, require_nonlocal_nts=True):
    """-> (ok, m_ms, bound_ms, detail). See the module docstring on what ok MEANS."""
    d = {"n_rows": len(rows), "notes": []}

    cand = [r for r in rows if r["reach"] != 0 and 1 <= r["stratum"] <= 15]
    d["n_reachable"] = len(cand)
    if not cand:
        d["notes"].append("no reachable peer with a sane stratum")
        return False, None, None, d

    # Trim on UNCERTAINTY, not on opinion: a peer's offset is good only to ~+/-delay/2
    # (path asymmetry), so a high-delay peer is UNCERTAIN, not WRONG. Drop it for low
    # weight; never count its opinion against the median.
    med_delay = _st.median(r["delay"] for r in cand)
    keep = [r for r in cand if r["delay"] <= 3 * med_delay] or cand
    for r in cand:
        if r not in keep:
            d["notes"].append(f"trimmed {r['addr']}: delay {r['delay']:.0f} ms "
                              f"> 3x median {med_delay:.0f} ms (uncertain, not wrong)")
    d["n_after_delay_trim"] = len(keep)

    m = _st.median(r["offset"] for r in keep)
    agree = [r for r in keep if abs(r["offset"] - m) <= eps_ms]
    d["m_ms"] = m
    d["n_agree"] = len(agree)
    d["agree"] = [r["addr"] for r in agree]
    d["outliers"] = [(r["addr"], r["offset"]) for r in keep if r not in agree]

    bound = eps_ms + _st.median(r["delay"] for r in agree) / 2 if agree else None
    d["bound_ms"] = bound

    if len(agree) < k:
        d["notes"].append(f"only {len(agree)} peers agree within {eps_ms:.0f} ms, need {k}")
        return False, m, bound, d

    if require_nonlocal_nts and not any(r["nts"] and not r["local"] for r in agree):
        d["notes"].append("no NON-LOCAL authenticated (NTS) peer among the agreeing set -- "
                          "a metro-wide spoof could walk a purely local set together")
        return False, m, bound, d

    return True, m, bound, d


def measure(k=DEFAULT_K, eps_ms=DEFAULT_EPS_MS):
    out = subprocess.run(["ntpq", "-pn"], capture_output=True, text=True, timeout=20).stdout
    return evaluate(parse_ntpq(out), k=k, eps_ms=eps_ms)


# ---------------------------------------------------------------- selftest
def _selftest():
    def row(addr, off, delay=20.0, reach=7, stratum=2, nts=True):
        return {"addr": addr, "stratum": stratum, "reach": reach, "delay": delay,
                "offset": off, "nts": nts, "local": _is_local(addr)}

    good = [row(f"1.2.3.{i}", 78 + i) for i in range(5)]
    cases = [
        ("6 public peers agree", good + [row("1.2.3.9", 80)], True,
         "the ordinary pass"),
        ("only 3 agree, k=4", good[:3], False,
         "not enough voters -- must REFUSE, not average what it has"),
        ("one falseticker 10 s off", good + [row("9.9.9.9", 10000)], True,
         "median unmoved, liar excluded from the agreeing set"),
        ("wild offset behind a 900 ms path", good + [row("8.8.8.8", -50000, delay=900)], True,
         "must be TRIMMED ON DELAY before its opinion can touch the median"),
        ("every peer unreachable", [row(f"1.2.3.{i}", 78, reach=0) for i in range(6)], False,
         "reach=0 is not an opinion"),
        ("stratum 16 (.INIT./.STEP.)", [row(f"1.2.3.{i}", 78, stratum=16) for i in range(6)], False,
         "an unsynced peer cannot bound us"),
        ("all-local LAN set, no NTS", [row(f"10.168.60.{i}", 78, nts=False) for i in range(6)], False,
         "a metro-wide spoof can walk a local set together"),
        ("THE 15-DAY CASE: peers agree we are 15 d off",
         [row(f"1.2.3.{i}", -1377134000.0 + i) for i in range(6)], True,
         "PASSES ON PURPOSE -- the MEASUREMENT is sound; refusing is the CALLER's policy"),
    ]
    bad = 0
    for label, rows, want, why in cases:
        ok, m, bound, d = evaluate(rows)
        flag = "OK " if ok == want else "FAIL"
        if ok != want:
            bad += 1
        mtxt = "None" if m is None else f"{m:+.1f} ms"
        print(f"  {flag} {label:44s} -> {'pass' if ok else 'refuse':6s} m={mtxt:>18s}  {why}")
        if d["notes"]:
            for n in d["notes"]:
                print(f"       note: {n}")

    # the 15-day case must ALSO hand back a usable magnitude, or the caller cannot act
    ok, m, bound, _ = evaluate([row(f"1.2.3.{i}", -1377134000.0 + i) for i in range(6)])
    if not (ok and m is not None and abs(m + 1377134000.0) < 10):
        print("  FAIL 15-day case did not return a usable m"); bad += 1
    else:
        print(f"  OK  15-day case returns m={m:+.0f} ms = {m/86400000:+.2f} days "
              f"-> caller has what it needs to REFUSE")
    print("  selftest PASS" if not bad else f"  selftest FAILED ({bad})")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    ok, m, bound, d = measure()
    print(f"ok={ok}  clock error m={m if m is None else f'{m:+.2f} ms'}  "
          f"bounded to +/-{bound if bound is None else f'{bound:.1f} ms'}")
    for kk, vv in d.items():
        print(f"  {kk}: {vv}")
    sys.exit(0 if ok else 1)
