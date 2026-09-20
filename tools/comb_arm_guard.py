#!/usr/bin/env python3
"""Refuse to arm a comb frequency the hardware cannot actually emit.

WHY THIS IS A SECOND ASSERTION AND NOT A TIGHTENING OF THE FIRST.  The project already
asserts `1e9 % per_ns == 0` at startup (docs/reference/instrumented-run-logging-schema.md).
That one is load-bearing and stays: it puts a comb edge on every whole PHC second, which is
what makes the comb's epoch offset structurally zero and a fringe intercept a PATH DELAY
rather than an uninterpretable constant.

It does not catch the failure that cost +64.00 ppm.  A PEROUT is programmed as a HALF-period
in integer nanoseconds, so a period that divides one second can still be unemittable if it is
odd:

    64 kHz -> per_ns = 15625 -> 1e9 % 15625 == 0        the existing assertion PASSES
           -> half-period 7812.5 ns, not an integer
           -> the part programs 7812 and emits 64004.096 Hz, +64.00 ppm

and that error is INVISIBLE downstream.  An error in the assumed comb frequency is linear in
harmonic number, and so is every line's baseband position, so it is absorbed completely into
the fitted frequency scale.  The line-fit residual stayed at 0.3 mHz while the answer was
64 ppm wrong.  Nothing internal to the measurement can detect it -- which is why it has to be
refused at arming time or not at all.

The two conditions together give the realisable set:

    per_ns even  AND  per_ns | 1e9    <=>    f = 2^c * 5^d  with  c <= 8, d <= 9

`realisable()` derives that set by brute force over per_ns and `_closed_form()` derives it
from the exponent characterisation; the self-test asserts they agree.  They are independent
derivations, so the agreement is a real check -- not the pn511_lit trap of generating a
literal from the same rule that then "verifies" it.

Not hardware-aware and imports nothing: it is arithmetic on a requested frequency, safe to
call from anything, and it touches no pin.
"""

NS_PER_S = 1_000_000_000


class CombFrequencyError(ValueError):
    """A comb frequency the hardware cannot emit, with the reason it cannot."""


def period_ns(freq_hz):
    """Exact integer PEROUT period for `freq_hz`, or raise saying why there isn't one."""
    if freq_hz <= 0:
        raise CombFrequencyError(f"comb frequency must be positive, got {freq_hz}")
    per = NS_PER_S / float(freq_hz)
    if per != int(per):
        raise CombFrequencyError(
            f"{freq_hz} Hz needs a period of {per:.4f} ns, which is not an integer "
            f"number of nanoseconds -- the part cannot express it."
        )
    return int(per)


def check(freq_hz=None, per_ns=None):
    """Return the realisable per_ns, or raise CombFrequencyError naming the violated rule.

    Give exactly one of `freq_hz` or `per_ns`.  Both checks run and both report the error
    the caller would otherwise have had to infer from a 64 ppm scale offset weeks later.
    """
    if (freq_hz is None) == (per_ns is None):
        raise TypeError("give exactly one of freq_hz= or per_ns=")
    if per_ns is None:
        per_ns = period_ns(freq_hz)
    per_ns = int(per_ns)
    f = NS_PER_S / per_ns

    # (1) HALF-period must be an integer ns -- the PEROUT is programmed as a half-period.
    if per_ns % 2:
        emitted = NS_PER_S / float(per_ns // 2 * 2)
        raise CombFrequencyError(
            f"{f:g} Hz (per_ns={per_ns}) has an ODD period, so its half-period is "
            f"{per_ns/2} ns and cannot be programmed. The part would emit ~{emitted:.3f} Hz, "
            f"{(emitted/f - 1)*1e6:+.2f} ppm off -- an error that is absorbed entirely into "
            f"the fitted frequency scale and is undetectable downstream."
        )

    # (2) Period must divide one second -- this is the epoch property, not hygiene.
    if NS_PER_S % per_ns:
        walk = NS_PER_S % per_ns
        raise CombFrequencyError(
            f"{f:g} Hz (per_ns={per_ns}) does not divide one second: remainder {walk} ns, so "
            f"the comb grid walks {walk} ns/s against the PPS. comb-pps stops being pinned at "
            f"zero and the fringe intercept stops meaning a path delay."
        )
    return per_ns


def assert_armable(freq_hz):
    """Call this immediately before arming. Raises rather than returning a bad frequency."""
    return check(freq_hz=freq_hz)


def realisable(lo_hz=1, hi_hz=1_000_000):
    """Every emittable comb frequency in [lo, hi], by brute force over the period."""
    out = []
    for per in range(2, NS_PER_S + 1, 2):
        if NS_PER_S % per:
            continue
        f = NS_PER_S // per
        if lo_hz <= f <= hi_hz:
            out.append(f)
        if f < lo_hz:
            break
    return sorted(out)


def _closed_form(lo_hz=1, hi_hz=1_000_000):
    """The same set from the exponent characterisation: f = 2^c*5^d, c <= 8, d <= 9."""
    out = set()
    for c in range(9):          # c <= 8 -- the half-period rule costs exactly one factor of 2
        for d in range(10):
            f = 2**c * 5**d
            if lo_hz <= f <= hi_hz:
                out.add(f)
    return sorted(out)


def _selftest():
    # The two derivations must agree, or the characterisation in the docstring is wrong.
    a, b = realisable(1000, 1_000_000), _closed_form(1000, 1_000_000)
    assert a == b, f"derivations disagree: only-brute={set(a)-set(b)} only-closed={set(b)-set(a)}"

    # The frequency actually in use must pass, with the period we believe it has.
    assert check(freq_hz=32000) == 31250

    # THE CASE THIS FILE EXISTS FOR: 64 kHz passes the OLD assertion and must fail the new one.
    assert NS_PER_S % 15625 == 0, "64 kHz really does satisfy the divisor rule"
    try:
        check(freq_hz=64000)
    except CombFrequencyError as e:
        assert "ODD period" in str(e) and "+64" in str(e), str(e)
    else:
        raise AssertionError("64 kHz was accepted -- the guard does not guard")

    # And the other rule still fires, so this did not replace it: 450 kHz walks 10 ns/s.
    try:
        check(per_ns=2222)
    except CombFrequencyError as e:
        assert "does not divide one second" in str(e) and "10 ns" in str(e), str(e)
    else:
        raise AssertionError("450 kHz was accepted")

    # A frequency with no integer period at all is refused before either rule.
    for bad in (7, 33000, 3):
        try:
            period_ns(bad)
        except CombFrequencyError:
            pass
        else:
            raise AssertionError(f"{bad} Hz was accepted")

    # Negative control: the guard must not simply reject everything.
    ok = [f for f in _closed_form(5000, 300000) if check(freq_hz=f)]
    assert len(ok) == 23, len(ok)
    print(f"selftest OK -- {len(ok)} realisable frequencies in 5-300 kHz, 64 kHz refused")


if __name__ == "__main__":
    import sys
    a = sys.argv[1:]
    if not a or a[0] == "--selftest":
        _selftest()
    elif a[0] == "--list":
        lo, hi = (int(float(x)) for x in (a[1:] + ["5000", "300000"])[:2])
        print(" ".join(f"{f/1000:g}k" for f in realisable(lo, hi)))
    else:
        try:
            print(f"OK: {float(a[0]):g} Hz -> per_ns={check(freq_hz=float(a[0]))}")
        except CombFrequencyError as e:
            sys.exit(f"REFUSED: {e}")
