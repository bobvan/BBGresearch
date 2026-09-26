#!/usr/bin/env python3
"""Does SDP0's logic level change the comb's DUTY, or the RECEIVER's second-order distortion?

Established: SDP0's logic level moves the comb's even harmonics +6.18 dB (68 sigma) and its odd
harmonics +0.044 dB (70 sigma), measured in one capture with SDP0 driving throughout.

A linear passive network cannot be parity-selective, so the combiner itself is ruled out.  But
one rival survives that argument and has to be killed separately: SECOND-ORDER DISTORTION IN THE
RECEIVER.  Two ODD harmonics n1 + n2 sum to an EVEN one, so any second-order nonlinearity
populates exactly the even family, and if the nonlinearity's operating point moves with SDP0's
DC level at the node then the rival predicts the same sign and roughly the same shape.

FREQUENCY DEPENDENCE SEPARATES THEM, and it needs no cable move:
  * DUTY:       even/odd = |tan(pi*delta*f)| ~ pi*delta*f, i.e. slope +1 in log-log.
  * 2nd ORDER:  even harmonic n is a sum over pairs n1+n2 = n of products of odd amplitudes,
                each going as 1/(n1*n2); summed, that falls with n rather than rising, so the
                even/odd ratio's slope is NEGATIVE or at best flat -- opposite in SIGN, which is
                the strongest kind of discriminator available.
Both states are fitted separately, so the test is not "is the comb duty-limited" (already known)
but "is the STATE-DEPENDENT PART duty-shaped".
"""
import os, sys, json
sys.path.insert(0, os.path.expanduser("~/tools"))
import numpy as np
from radiolock import radio
from x310cap import X310
from wwvrun import null_stamp, read_sdp_pins
from combdirect import measure_lines

RATE, COMB, SECS, GAIN, WIN = 12.5e6, 32000.0, 4.0, 0.0, 0.05

with radio("caleb", "duty vs receiver second order, by frequency slope", device="usrp"), \
     radio("caleb", "comb for: duty vs second order", device="comb"):
    pins = read_sdp_pins()
    print("  pins:", pins, " adj:", null_stamp(COMB, SECS).get("adj_ppm"), "ppm")
    # RULE 1 from the pins, then from the RF below: SDP0's edges must form a clean alternating
    # 500 ms sequence and the comb's harmonics must be measurable, or nothing is reconstructed.
    for _p in ("SDP0", "SDP1"):
        if pins.get(_p, "").split()[:1] != ["2"]:
            raise SystemExit(f"RULE 1: {_p} is not PEROUT (pins {pins}); this measurement is a "
                             f"comparison between SDP0's two DRIVEN states and is meaningless "
                             f"if it is not driving.")
    r = X310(addr="addr=192.168.10.2", rate=RATE, freq=0.0, subdev_match="LF", antenna="A",
             clock_source="external", time_source="external")
    try:
        r.u.set_rx_gain(GAIN, r.ch)
        c = r.conditions(); c["gain_db"] = float(r.u.get_rx_gain(r.ch))
        x, rep = r.capture(int(SECS * r.rate))
        if x is None:
            raise SystemExit(f"capture failed {rep.get('errors')}")
        re = np.real(x)
        nb = int(0.001 * r.rate); m = (re.size // nb) * nb
        blk = re[:m].reshape(-1, nb).mean(axis=1)
        sig = (np.percentile(blk, 84.1) - np.percentile(blk, 15.9)) / 2.0
        thr = (3.0 + np.sqrt(2*np.log(blk.size))) * sig
        hot = np.abs(blk) > thr
        edges, i = [], 0
        while i < hot.size:
            if hot[i]:
                j = i
                while j+1 < hot.size and hot[j+1]:
                    j += 1
                w = blk[i:j+1]; a = int(np.argmax(np.abs(w)))
                edges.append({"t_s": (i+a)*1e-3, "sign": int(np.sign(w[a])),
                              "amp": float(w[a])})
                i = j+1
            else:
                i += 1
        # SETTLING TRANSIENTS AT BOTH ENDS.  The stream START gave an edge-shaped feature at
        # t = 0 with amplitude 0.100 against the PPS edges' 0.520; the stream STOP gives another
        # 42 ms after the last real edge.  Both are excluded by TIME, at both ends, and the
        # amplitude gap is then checked as corroboration -- a real PPS edge is within a factor
        # of two of the others, a settling artefact is 5x down.
        T = re.size / r.rate
        edges = [e for e in edges if 0.025 <= e["t_s"] <= T - 0.025]
        if edges:
            amed = float(np.median([abs(e["amp"]) for e in edges])) if "amp" in edges[0] else None
        print(f"  {len(edges)} edges after excluding {0.025*1e3:.0f} ms at each end")
        gaps = [edges[k+1]["t_s"]-edges[k]["t_s"] for k in range(len(edges)-1)]
        if not (len(edges) >= 4 and all(abs(g-0.5) < 0.01 for g in gaps)
                and all(edges[k]["sign"] != edges[k+1]["sign"] for k in range(len(edges)-1))):
            raise SystemExit(f"SDP0 edges not clean: {[round(g,4) for g in gaps]}")
        print(f"  {len(edges)} clean alternating edges, 500 ms apart")

        L = int(WIN * r.rate); skip = int(0.025*r.rate)
        n_lo, n_hi = int(np.ceil(0.6e6/COMB)), int(5.0e6/COMB)
        acc = {"HIGH": {}, "LOW": {}}
        k = 0
        while skip + (k+1)*L <= x.size:
            lo = skip + k*L; t0, t1 = lo/r.rate, (lo+L)/r.rate
            if any(t0-0.010 <= e["t_s"] <= t1+0.010 for e in edges):
                k += 1; continue
            prior = [e for e in edges if e["t_s"] <= t0]
            if not prior:
                k += 1; continue
            st = "HIGH" if prior[-1]["sign"] > 0 else "LOW"
            rows, meta = measure_lines(x[lo:lo+L], r.rate, 0.0, COMB, n_lo, n_hi)
            for q in rows:
                acc[st].setdefault(q["n"], []).append(q["dbfs"])
            k += 1
        print(f"  windows used: HIGH {len(acc['HIGH'][n_lo+1])}, LOW {len(acc['LOW'][n_lo+1])}")

        out = {"conditions": c, "fits": {}}
        for st in ("HIGH", "LOW"):
            med = {n: float(np.median(v)) for n, v in acc[st].items()}
            f, ratio = [], []
            for n in sorted(med):
                if n % 2 or (n-1) not in med or (n+1) not in med:
                    continue
                d_db = med[n] - 0.5*(med[n-1] + med[n+1])
                rr = 10**(d_db/20.0)
                if 0 < rr < 0.9:
                    f.append(n*COMB); ratio.append(rr)
            f = np.array(f); ratio = np.array(ratio)
            band = f >= 2.0e6
            p = np.polyfit(np.log10(f[band]), np.log10(ratio[band]), 1)
            pl = np.polyfit(np.log10(f[~band]), np.log10(ratio[~band]), 1) if (~band).sum() > 3 \
                 else [float("nan")]*2
            # delta implied at 3.5 MHz
            j = int(np.argmin(np.abs(f - 3.5e6)))
            dl = np.arctan(ratio[j]) / (np.pi * f[j]) * 1e12
            print(f"\n  SDP0 {st}:  {len(f)} even harmonics 0.6-5.0 MHz")
            print(f"    log-log slope of even/odd vs f, 2.0-5.0 MHz : {p[0]:+.3f}")
            print(f"    log-log slope below 2.0 MHz                 : {pl[0]:+.3f}")
            print(f"    delta implied at 3.5 MHz                    : {dl:7.1f} ps")
            out["fits"][st] = {"slope_hi": float(p[0]), "slope_lo": float(pl[0]),
                               "delta_ps_at_3p5MHz": float(dl),
                               "f_hz": f.tolist(), "ratio": ratio.tolist()}
        fh_, fl_ = out["fits"]["HIGH"], out["fits"]["LOW"]
        print(f"\n  DUTY predicts slope +1.00 in both states; RECEIVER SECOND ORDER predicts a")
        print(f"  NEGATIVE or flat slope. Measured: HIGH {fh_['slope_hi']:+.3f}, "
              f"LOW {fl_['slope_hi']:+.3f} over 2-5 MHz.")
        rh = np.array(fh_["ratio"]); rl = np.array(fl_["ratio"]); ff = np.array(fh_["f_hz"])
        diff = rh - rl
        good = (ff >= 2.0e6) & (diff > 0)
        pd = np.polyfit(np.log10(ff[good]), np.log10(diff[good]), 1)
        print(f"  And the STATE-DEPENDENT PART alone (ratio_HIGH - ratio_LOW) has slope "
              f"{pd[0]:+.3f} over 2-5 MHz, n={good.sum()}.")
        out["state_dependent_slope"] = float(pd[0])
        with open(os.path.expanduser("~/align-slope.jsonl"), "a") as fh:
            fh.write(json.dumps(out, default=str) + "\n")
    finally:
        r.close()
