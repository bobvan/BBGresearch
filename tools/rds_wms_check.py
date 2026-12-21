#!/usr/bin/env python3
"""Check bbgad_rds's marks against the REAL watermark solution on one kept capture (Caleb, 2026-12-21).  A validation, not a
selftest: the arm's selftest passes a sidecar wms record and a linear t_of, so a tightened wms contract would not show there.
Run it after any change to wms or to the arm's timing path, on a kept rds-cv capture (Caleb's callers-of-wms rule).

    rds_wms_check.py CAPTURE.iq CAPTURE.json [--stations 90.1,91.5] [--tol-us 1.0]

1. Solves wms ONCE, in memory: nothing is written beside the capture (the record is handed to the arm through a temporary copy
   of the sidecar carrying it, which the arm reads as "sidecar").
2. Prints the record's gate fields: per X segment its comb coherence and fine-time source (comb_at_X / bridge / count), test 3
   (PPS against comb), test 4 (closure and its tolerance, per anchor pair), and the ADC peak per segment.
3. Runs process_capture on that record and, at every clock-time group's end, compares wms.t_of (the fine-time model) with
   wms.t_of_count (a straight count from the nearest anchor): they should agree to about a microsecond across an X.
Prints only DIFFERENCES between the two models and counts, never a mark or a lateness (those are delay-class once two hosts
are compared: docs/reference/site-privacy-and-rounding.md).  Exit 0 when the record is a PASS, at least one mark was made, and
every mark agrees within --tol-us; 1 otherwise."""
import argparse, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "src", "bbg")); sys.path.insert(0, HERE)


def gate_summary(rec, side):
    print(f"wms {rec.get('verdict')}  why {rec.get('why')}")
    for x in rec.get("x") or []:
        c = x.get("comb_at_x") or {}; ft = x.get("fine_time") or {}
        coh = c.get("coh"); print(f"  X{x.get('i')} {float(x.get('fc_hz', 0)) / 1e6:.3f} MHz: comb coherence "
                                  f"{'n/a' if coh is None else f'{coh:.2f}'}, fine time {ft.get('source')}  {ft.get('why') or ''}")
    t3 = (rec.get("tests") or {}).get("3_pps_vs_comb") or {}
    print(f"  test 3 (PPS vs comb): pass {t3.get('pass')}  pairs {len(t3.get('pairs') or [])}")
    for p in ((rec.get("tests") or {}).get("4_closure") or {}).get("pairs") or []:
        print(f"  test 4 Q{p['q'][0]}->Q{p['q'][1]}: gap {p['gap_s']:.2f} s, closure {p['closure_ns']:+.1f} ns, tol {p['tol_ns']:.0f} ns, "
              f"rate change {p['rate_change_ppb']:+.1f} ppb, X on bridge {p['x_on_bridge']} -> {'pass' if p['pass'] else 'FAIL'}")
    for s in side.get("segments") or []:
        print(f"  segment {s.get('i')} {s.get('role')} {float(s['fc_hz']) / 1e6:.3f} MHz: ADC peak {s.get('adc_peak')}  rms {s.get('adc_rms')}  "
              f"clip {s.get('clip_frac')}")


def run_check(iq, meta, only=None, tol_us=1.0):
    """-> (rc, rec, marks).  The whole check on one capture; see the module docstring."""
    import wms, bbgad_rds
    mm, side = wms.load_capture(iq, meta)
    rec = side.get("wms") or wms.solve(mm, side, device=side.get("device"))
    gate_summary(rec, side)
    if rec.get("verdict") != "PASS":
        print("NOT a PASS: the arm would refuse this capture"); return 1, rec, []
    with tempfile.TemporaryDirectory() as td:
        meta2 = os.path.join(td, "capture.json"); obs = os.path.join(td, "obs.jsonl")
        with open(meta) as fh: s2 = json.load(fh)
        s2["wms"] = rec
        with open(meta2, "w") as fh: json.dump(s2, fh, default=float)
        cap = {"iq": iq, "meta": meta2, "item": side.get("item"), "slewed": False}
        out = bbgad_rds.process_capture(cap, "rds_wms_check", obs, None, only=only)
    bad = 0
    for o in out:
        n = o["input_sample"]; w1, f1 = wms.t_of(rec, n); w2, f2 = wms.t_of_count(rec, n)
        d_us = ((int(w1) - int(w2)) + (float(f1) - float(f2))) * 1e6; ok = abs(d_us) <= tol_us; bad += not ok
        print(f"  {o['sigclock']} {o['ct']['hour']:02d}:{o['ct']['minute']:02d} copy {o['copy']}: fine time {o.get('fine_time_source')}, "
              f"t_of minus t_of_count {d_us:+.3f} us -> {'ok' if ok else 'BEYOND ' + str(tol_us) + ' us'}")
    print(f"marks {len(out)}, beyond tolerance {bad}")
    return (0 if out and not bad else 1), rec, out


def selftest():
    """Fire the check once through a REAL wms.solve: wms's own simulator (a u8 one-stream capture at 2.4 MS/s, Q 30.048 MHz 2 s /
    X 101.5 MHz 8 s / Q2 2 s, comb and PPS on the tick grid, the RTL retune slip, host NewHat) with rdsct's synthetic FM station
    added inside the X.  Requires: the record a PASS, one clock-time group found, t_of and t_of_count agreeing to 1 us, and the
    group END within 10 us of the simulator's PHC truth at the sample where the group was placed (the arm's own selftest uses a
    linear t_of; this is the arm through the real one).  Takes about a minute on gt."""
    import numpy as np, wms, rdsct
    fs = 2.4e6; fx = 101.5e6
    # the comb at the X is set WEAK (0.02 against 0.25 by default), as on air: BBG0's FM comb lines are 1.2-2.7 dB over their local
    # floor in 4 kHz windows while a station is tens of dB up.  At the default a comb line inside the channel is as strong as the
    # station and the FM discriminator cannot hold it (tried 2026-12-21: 0 groups); with it weak the X rides the bridge
    xi, side, truth = wms._sim(fs=fs, plan=((30.048e6, 2.0), (fx, 8.0), (30.048e6, 2.0)), fmt="U8_IQ", host="NewHat", xfer=32768,
                               x_comb_amp=0.02)
    seg = next(g for g in side["segments"] if float(g["fc_hz"]) == fx)
    st, tr, t0 = rdsct.synth(fs=fs, secs=7.0, f_off=-420e3, ct_error=0.0371, snr_db=40.0)
    s0 = int(seg["start"]) + int(0.5 * fs); assert s0 + st.size <= int(seg["end"])
    v = (xi.astype(np.float32) - 127.5) / 127.5; z = v[0::2] + 1j * v[1::2]; del v
    # the simulator's noise is 0.16 of full scale rms, which leaves a station at 0.3 only ~17 dB over it in its channel: too
    # weak for RDS (tried 2026-12-21: 16 groups in 7 s, the clock-time group lost).  The X is scaled to 0.4 (the anchors are
    # untouched) and the station put at 0.5, about 29 dB over the noise in its channel, a strong local station
    z[int(seg['start']):int(seg['end'])] *= 0.4
    z[s0:s0 + st.size] += 0.5 * st
    xi = np.empty(2 * z.size, np.uint8)
    xi[0::2] = np.clip(np.round(z.real * 127.5 + 127.5), 0, 255); xi[1::2] = np.clip(np.round(z.imag * 127.5 + 127.5), 0, 255); del z
    with tempfile.TemporaryDirectory(dir="/dev/shm" if os.path.isdir("/dev/shm") else None) as td:
        iq = os.path.join(td, "sim.iq"); meta = os.path.join(td, "sim.json"); xi.tofile(iq); del xi
        with open(meta, "w") as fh: json.dump(side, fh, default=float)
        rc, rec, out = run_check(iq, meta, only=None, tol_us=1.0)
    assert rec.get("verdict") == "PASS", rec.get("why")
    assert rc == 0 and len(out) == len(tr) == 1, (rc, len(out), len(tr))
    n_end = s0 + (tr[0]["t_end"] - t0) * fs                                  # RECORDED sample where the group was put to end
    wt, ft = truth(n_end); o = out[0]
    err_us = ((o["mark_phc_ns"] - int(wt) * 10 ** 9) - float(ft) * 1e9) / 1e3
    assert abs(err_us) < 10.0, err_us
    print(f"rds_wms_check selftest OK: through a real wms.solve ({out[0].get('fine_time_source')} at the X), one group, "
          f"t_of = t_of_count to 1 us, group end {err_us:+.1f} us from the simulator's truth (10 us allowed)")
    return 0


def main():
    if "--selftest" in sys.argv: return selftest()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("iq"); ap.add_argument("meta")
    ap.add_argument("--stations", default=None, help="comma-separated MHz (default: every station found)")
    ap.add_argument("--tol-us", type=float, default=1.0)
    ap.add_argument("--selftest", action="store_true", help="fire the check once on a simulated capture (no hardware)")
    a = ap.parse_args()
    only = [float(x) * 1e6 for x in a.stations.split(",")] if a.stations else None
    return run_check(a.iq, a.meta, only=only, tol_us=a.tol_us)[0]


if __name__ == "__main__":
    sys.exit(main())
