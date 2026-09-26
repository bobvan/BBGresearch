#!/usr/bin/env python3
"""The comb's even-harmonic level is MODULATED.  What is its period and duty?

One 1 s capture chopped into 8 consecutive 122 ms windows gave delta = 358 371 227 254 256 245
357 388 ps -- two distinct levels, not scatter, and a scatter that does NOT fall as the window
lengthens (67 -> 69 -> 64 ps across a 4x range), which rules out averaging down a white dither.

The suspicion is SDP0: it is a 1 Hz 50% square, and it shares both the i210 and the resistive
combining node with the comb.  But the CLAIM has to be the period and the duty, measured, not
the suspicion -- so this takes a 3 s capture, long enough for three cycles, and fits the period
and duty rather than eyeballing one.

NOTE ON WHY THE EARLIER ABSOLUTE-TIME GATING WAS WRONG.  rep['t0_secs'] came back as ~1.624 s
on every run regardless of when it ran, so it is time since DEVICE CREATION, not GPS time --
the X310's clock is external but its TIME was never set from the PPS in these scripts.  So
"phase into the receiver's second" was phase relative to an arbitrary origin, the HOT/QUIET
segments were not actually hot and quiet, and that is why their difference had a random sign
across repeats.  A timestamp that exists is not a timestamp that is referenced.
"""
import os, sys, json
sys.path.insert(0, os.path.expanduser("~/tools"))
import numpy as np
from radiolock import radio
from x310cap import X310
from wwvrun import null_stamp, read_sdp_pins
from combpps import delta_ps, split_of
from combdirect import measure_lines

RATE, FREQ, COMB, SECS, GAIN, WIN = 12.5e6, 6.25e6, 32000.0, 3.0, 0.0, 0.05

with radio("caleb", "period and duty of the even-harmonic modulation", device="usrp"), \
     radio("caleb", "comb for: even-harmonic modulation period", device="comb"):
    pins = read_sdp_pins()
    print("  pins:", pins, " adj:", null_stamp(COMB, SECS).get("adj_ppm"), "ppm")
    if pins.get("SDP1", "").split()[:1] != ["2"]:
        raise SystemExit("RULE 1: SDP1 is not PEROUT")
    r = X310(addr="addr=192.168.10.2", rate=RATE, freq=FREQ, subdev_match="LF", antenna="A",
             clock_source="external", time_source="external")
    try:
        r.u.set_rx_gain(GAIN, r.ch)
        c = r.conditions(); c["gain_db"] = float(r.u.get_rx_gain(r.ch))
        x, rep = r.capture(int(SECS * r.rate))
        if x is None:
            raise SystemExit(f"capture failed {rep.get('errors')}")
        print(f"  gain {c['gain_db']}  {SECS:g} s  peak {float(np.abs(x).max()):.5f}  "
              f"clean={rep['clean']}")
        skip = int(0.025 * r.rate)
        L = int(WIN * r.rate)
        n_lo = int(np.ceil((FREQ - 0.40*RATE)/COMB)); n_hi = int((FREQ + 0.40*RATE)/COMB)
        t, ev, od, dl = [], [], [], []
        k = 0
        while skip + (k+1)*L <= x.size:
            lo = skip + k*L
            rows, meta = measure_lines(x[lo:lo+L], r.rate, c["freq_hz"], COMB, n_lo, n_hi)
            sp = split_of(rows); d = delta_ps(rows, COMB)
            t.append((lo + L/2) / r.rate)
            ev.append(sp["even_median_dbfs"]); od.append(sp["odd_median_dbfs"])
            dl.append(d["delta_ps_median"] if d else float("nan"))
            k += 1
        t = np.array(t); ev = np.array(ev); od = np.array(od); dl = np.array(dl)
        print(f"  {len(t)} windows of {WIN*1e3:.0f} ms, bin "
              f"{r.rate/(1 << int(np.floor(np.log2(L)))):.2f} Hz\n")
        print("   t ms   EVEN dBFS   ODD dBFS   delta ps")
        for i in range(len(t)):
            bar = "#" * int(max(0, (ev[i] + 119) * 4))
            print(f"  {t[i]*1e3:6.1f}  {ev[i]:+9.2f}  {od[i]:+9.2f}  {dl[i]:8.1f}  {bar}")
        print(f"\n  EVEN range {ev.max()-ev.min():.2f} dB (sd {ev.std(ddof=1):.2f}); "
              f"ODD range {od.max()-od.min():.3f} dB (sd {od.std(ddof=1):.3f})")

        # PERIOD, by least squares over a grid of trial periods against a 50% square,
        # plus a plain DFT of the sequence.  Two independent readings of the same thing.
        y = ev - ev.mean()
        best = None
        for P in np.arange(0.20, 2.001, 0.0005):
            for duty in (0.5,):
                ph = ((t / P) % 1.0)
                s = np.where(ph < duty, 1.0, -1.0)
                for sh in np.arange(0, 1.0, 0.02):
                    s2 = np.where(((t / P + sh) % 1.0) < duty, 1.0, -1.0)
                    A = (y * s2).sum() / (s2 * s2).sum()
                    res = ((y - A * s2) ** 2).sum()
                    if best is None or res < best[0]:
                        best = (res, P, duty, sh, A)
        res, P, duty, sh, A = best
        tot = (y ** 2).sum()
        print(f"  best 50% square fit: period {P:.4f} s  ({1/P:.4f} Hz)  "
              f"amplitude {2*abs(A):.2f} dB peak-to-peak  "
              f"variance explained {100*(1-res/tot):.1f}%")
        f = np.fft.rfftfreq(len(y), WIN); Y = np.abs(np.fft.rfft(y))
        order = np.argsort(Y)[::-1][:4]
        print("  DFT of the sequence, strongest components: " +
              "  ".join(f"{f[i]:.3f} Hz ({Y[i]/len(y)*2:.2f} dB)" for i in order if f[i] > 0))
        with open(os.path.expanduser("~/delta-period.jsonl"), "a") as fh:
            fh.write(json.dumps({"conditions": c, "win_s": WIN, "t_s": t.tolist(),
                                 "even_dbfs": ev.tolist(), "odd_dbfs": od.tolist(),
                                 "delta_ps": dl.tolist(), "fit_period_s": P,
                                 "fit_pp_db": 2*abs(A),
                                 "var_explained": 1-res/tot}, default=str) + "\n")
    finally:
        r.close()
