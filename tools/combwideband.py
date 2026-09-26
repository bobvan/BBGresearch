#!/usr/bin/env python3
"""Is delta constant over the FULL band, 1.3-11.2 MHz, in the SDP0-LOW state?

delta was shown constant at 235-248 ps over 1.3-5.0 MHz, but only at DC centre, because that is
the only tuning where SDP0's edges are visible and the state can be read from its own signal.
3.9:1 is a good lever; 8.8:1 is much better, and it is available at 6.25 MHz centre where the band
runs 1.28-11.23 MHz.

IDENTIFYING THE STATE WITHOUT SDP0's EDGES, without circularity.  The states are identified by the
even level in the 8-11 MHz harmonics, and delta's constancy is then tested on 1.28-8.0 MHz -- so
the harmonics that DEFINE the partition are disjoint from the harmonics that TEST the claim.  The
existence of two states was established independently at DC against SDP0's own signed edges; only
the phase is being recovered here, and the question asked of the wide band ("is delta constant with
frequency within a state") is not the question the partition answers.

Every level is floor-subtracted and every line must stand 15 dB clear, because the unsubtracted
version of this measurement understated the state effect by 0.9 dB and pushed most of one state's
even harmonics below measurability.
"""
import os, sys, json
sys.path.insert(0, os.path.expanduser("~/tools"))
import numpy as np
from radiolock import radio
from x310cap import X310
from wwvrun import null_stamp, read_sdp_pins
from combdirect import measure_lines

RATE, FREQ, COMB, SECS, GAIN, MARGIN = 12.5e6, 6.25e6, 32000.0, 4.0, 0.0, 15.0
SCAN_WIN, STATE_WIN = 0.05, 0.40
ID_LO, ID_HI = 8.0e6, 11.0e6       # harmonics that identify the state
TEST_HI = 8.0e6                    # harmonics that test delta's constancy (disjoint)

def netpow(rows):
    d = {}
    for q in rows:
        pw = 10**(q["dbfs"]/10.0); fl = 10**((q["dbfs"]-q["db_over_floor"])/10.0)
        d[q["n"]] = (pw - fl, q["db_over_floor"])
    return d

def ratio_band(d, f_lo, f_hi):
    v = []
    for n in d:
        if n % 2 or (n-1) not in d or (n+1) not in d: continue
        f = n*COMB
        if not (f_lo <= f <= f_hi): continue
        a, mg = d[n]; o1, _ = d[n-1]; o2, _ = d[n+1]
        if a <= 0 or o1 <= 0 or o2 <= 0 or mg < MARGIN: continue
        v.append(10*np.log10(a) - 0.5*(10*np.log10(o1) + 10*np.log10(o2)))
    return float(np.mean(v)) if v else np.nan

with radio("caleb", "delta constancy over 1.3-11.2 MHz", device="usrp"), \
     radio("caleb", "comb for: wideband delta constancy", device="comb"):
    pins = read_sdp_pins()
    print("  pins:", pins, " adj:", null_stamp(COMB, SECS).get("adj_ppm"), "ppm")
    for q in ("SDP0", "SDP1"):
        if pins.get(q, "").split()[:1] != ["2"]:
            raise SystemExit(f"RULE 1: {q} is not PEROUT (pins {pins})")
    r = X310(addr="addr=192.168.10.2", rate=RATE, freq=FREQ, subdev_match="LF", antenna="A",
             clock_source="external", time_source="external")
    try:
        r.u.set_rx_gain(GAIN, r.ch)
        c = r.conditions(); c["gain_db"] = float(r.u.get_rx_gain(r.ch))
        x, rep = r.capture(int(SECS*r.rate))
        if x is None:
            raise SystemExit(f"capture failed {rep.get('errors')}")
        print(f"  gain {c['gain_db']}  centre {FREQ/1e6:g} MHz  {SECS:g} s  "
              f"peak {np.abs(x).max():.5f}  clip {float(np.mean(np.abs(x)>0.95))*100:.4f}%  "
              f"clean={rep['clean']}")
        n_lo = int(np.ceil((FREQ-0.40*RATE)/COMB)); n_hi = int((FREQ+0.40*RATE)/COMB)
        skip = int(0.025*r.rate)

        # --- step 1: recover the square's phase from the 8-11 MHz evens only ---------
        L1 = int(SCAN_WIN*r.rate); tt, ser = [], []
        k = 0
        while skip + (k+1)*L1 <= x.size - skip:
            lo = skip + k*L1
            rows, _ = measure_lines(x[lo:lo+L1], r.rate, FREQ, COMB, n_lo, n_hi)
            ser.append(ratio_band(netpow(rows), ID_LO, ID_HI))
            tt.append((lo+L1/2)/r.rate); k += 1
        tt = np.array(tt); ser = np.array(ser)
        y = ser - np.nanmean(ser)
        best = None
        for P in np.arange(0.99, 1.0101, 0.0005):
            for sh in np.arange(0, 1.0, 0.005):
                s = np.where(((tt/P+sh) % 1.0) < 0.5, 1.0, -1.0)
                A = np.nansum(y*s)/np.nansum(s*s); res = np.nansum((y-A*s)**2)
                if best is None or res < best[0]: best = (res, P, sh, A)
        res, P, sh, A = best
        print(f"  phase recovered from {ID_LO/1e6:g}-{ID_HI/1e6:g} MHz only: period {P:.4f} s, "
              f"{2*abs(A):.2f} dB pp, {100*(1-res/np.nansum(y**2)):.1f}% of variance")
        # state intervals: boundaries where the square flips
        ph = ((tt/P + sh) % 1.0)
        hi_state = ph < 0.5
        if A < 0: hi_state = ~hi_state          # "HI" = the higher-even state
        bnd = [0.0] + [0.5*(tt[i]+tt[i+1]) for i in range(len(tt)-1)
                       if hi_state[i] != hi_state[i+1]] + [float(x.size/r.rate)]

        # --- step 2: one 400 ms window inside each interval --------------------------
        L2 = int(STATE_WIN*r.rate); acc = {"HI": [], "LO": []}
        for i in range(len(bnd)-1):
            mid = 0.5*(bnd[i]+bnd[i+1])
            if bnd[i+1]-bnd[i] < STATE_WIN + 0.05: continue
            lo = int((mid - STATE_WIN/2)*r.rate)
            if lo < skip or lo+L2 > x.size-skip: continue
            j = int(np.argmin(np.abs(tt-mid)))
            rows, _ = measure_lines(x[lo:lo+L2], r.rate, FREQ, COMB, n_lo, n_hi)
            acc["HI" if hi_state[j] else "LO"].append(netpow(rows))
        print(f"  {STATE_WIN*1e3:.0f} ms state windows: HI {len(acc['HI'])}, LO {len(acc['LO'])}")

        out = {"conditions": c, "period_s": P, "states": {}}
        for st in ("HI", "LO"):
            if not acc[st]: continue
            per = {}
            for d in acc[st]:
                for n, (v, mg) in d.items():
                    if v > 0: per.setdefault(n, []).append((v, mg))
            net = {n: (float(np.median([a for a,_ in v])),
                       float(np.median([b for _,b in v]))) for n, v in per.items()}
            f, rr = [], []
            for n in sorted(net):
                if n % 2 or (n-1) not in net or (n+1) not in net: continue
                a, mg = net[n]
                if mg < MARGIN: continue
                b = np.sqrt(0.5*(net[n-1][0]+net[n+1][0])); q = np.sqrt(a)/b
                if 0 < q < 0.9: f.append(n*COMB); rr.append(q)
            f = np.array(f); rr = np.array(rr)
            dl = np.arctan(rr)/(np.pi*f)*1e12
            print(f"\n  SDP0 {st}:  {len(f)} even harmonics {f.min()/1e6:.2f}-{f.max()/1e6:.2f} MHz")
            print(f"    {'band MHz':>13} {'n':>4} {'slope':>7} {'delta ps':>18}")
            for lo_, hi_ in ((1.28e6,2e6),(2e6,3e6),(3e6,4e6),(4e6,5e6),(5e6,6.5e6),
                             (6.5e6,8e6),(8e6,9.5e6),(9.5e6,11.3e6)):
                m = (f>=lo_)&(f<=hi_)
                if m.sum() > 3:
                    s = np.polyfit(np.log10(f[m]), np.log10(rr[m]), 1)[0]
                    print(f"    {lo_/1e6:5.2f}-{hi_/1e6:5.2f} {m.sum():4d} {s:+7.3f} "
                          f"   {np.median(dl[m]):7.1f} +- {np.std(dl[m]):5.1f}")
            mt = f <= TEST_HI
            print(f"    TEST BAND {f[mt].min()/1e6:.2f}-{TEST_HI/1e6:g} MHz (disjoint from the "
                  f"{ID_LO/1e6:g}-{ID_HI/1e6:g} MHz used to identify the state):")
            print(f"      delta {np.median(dl[mt]):.1f} +- {np.std(dl[mt]):.1f} ps  "
                  f"({100*np.std(dl[mt])/np.median(dl[mt]):.1f}% over "
                  f"{f[mt].max()/f[mt].min():.1f}:1 in frequency)   slope "
                  f"{np.polyfit(np.log10(f[mt]), np.log10(rr[mt]), 1)[0]:+.3f}")
            out["states"][st] = {"f_hz": f.tolist(), "ratio": rr.tolist(),
                                 "delta_ps": dl.tolist()}
        with open(os.path.expanduser("~/wideband-delta.jsonl"), "a") as fh:
            fh.write(json.dumps(out, default=str) + "\n")
    finally:
        r.close()
