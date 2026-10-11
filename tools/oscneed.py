"""oscneed -- Error of a clock steered by SoOP observations alone, by oscillator class: E = min over tau of
sqrt(TDEV_cv(tau)^2 + (sigma_y*tau)^2), tau >= T0 (no averaging below one observation).  DERIVED, order-of-magnitude.
Page: docs/design/oscillator-need-and-the-soop-floor.md.  Usage: oscneed.py (no arguments; CV holds the measured curve).
"""
import math
# MEASURED 2026-10-11, 3-arm mean common view MadHat-NewHat, 30 s cadence (2.9 h) to 960 s; 240 s-era history beyond.
CV = [(30, 33), (60, 19), (120, 18), (240, 17), (480, 17), (960, 15), (1920, 30), (3840, 28), (7680, 25)]
FLOOR = 16.0
def tdev(t, cv):
    if t <= cv[0][0]: return cv[0][1]
    for (a, va), (b, vb) in zip(cv, cv[1:]):
        if a <= t <= b:
            f = math.log(t / a) / math.log(b / a); return math.exp(math.log(va) + f * math.log(vb / va))
    return cv[-1][1]
def two_sdr(cv):          # halve T0: white part /sqrt(2) (independent noise assumed: an UPPER bound on the benefit)
    out = [(15, math.sqrt((33**2 - FLOOR**2) + FLOOR**2))]
    out += [(t, math.sqrt(max(v**2 - FLOOR**2, 0) / 2 + FLOOR**2)) for t, v in cv]
    return out
def E(sy, cv, t0):
    best = None
    t = t0
    while t <= 20000:
        e = math.sqrt(tdev(t, cv)**2 + (sy * t * 1e9)**2)
        if best is None or e < best[0]: best = (e, t)
        t *= 1.05
    return best
CLS = [("NewHat XO, 240 s era (measured)", 3e-8), ("NewHat XO, 30 s era (measured)", 8e-9),
       ("MadHat XO (measured, 30 s)", 1.1e-8),
       ("TCXO, outdoor (assumed)", 1e-9), ("TCXO, benign (assumed)", 3e-10), ("knee region", 1e-10),
       ("OCXO (assumed)", 1e-11), ("double-oven OCXO (assumed)", 2e-12), ("rubidium (assumed)", 1e-12)]
print(f"{'oscillator':34s} {'sigma_y':>8s} {'1 SDR E, ns':>12s} {'at tau':>8s} {'2 SDRs E, ns':>13s}")
for name, sy in CLS:
    e1, t1 = E(sy, CV, 30); e2, t2 = E(sy, two_sdr(CV), 15)
    print(f"{name:34s} {sy:8.0e} {e1:12.0f} {t1:7.0f}s {e2:13.0f}")
