#!/usr/bin/env python3
"""Reduce nightscan runs to per-tune statistics WITH THE COMB MASKED, and compare run groups.

Why a second pass: nightscan's in-loop statistics were computed before anyone knew the injected comb was
in every direct-sampling capture (and, weakly, in the VHF/UHF ones). Its odd-harmonic lines at
n*32 kHz (n odd) and their sawtooth PM satellites at +-8 kHz sit 17-50 dB over the band median, so the
stored top peaks and occupancy of the direct rows are comb, not stations. This pass recomputes every
statistic from the stored per-capture PSDs (1 kHz bins, float16 dB(P)) with those bins masked, and
aggregates per (group, dongle, tune). Nothing here needs the raw; nothing here is a reference claim.

Masking: |f - k*32000| <= 2 kHz for EVERY integer k (even-position lines were found at MF/HF ~6 dB below
the odd ones), and |f - (k*32000 +- 8000)| <= 1.5 kHz, applied to every capture (~22 % of the band; a
masked bin in a comb-free capture biases nothing).
Also masked: DC +-3 bins and the outer 10 % of the span (decimation roll-off), as in nightscan.

Usage: nightreduce.py OUT.json GROUP=DIR[,DIR...] [GROUP=DIR ...]
  e.g. nightreduce.py night.json indoor=run1/BBG0,run2/BBG0 outdoor=run4/BBG0,run5/BBG0
Then: nightreduce.py --table OUT.json   prints the comparison table (markdown).
"""
import json, os, sys, glob, time
import numpy as np

def comb_mask(f):
    """Mask EVERY 32 kHz multiple (both parities) +-2 kHz and the +-8 kHz sawtooth satellites +-1.5 kHz.
    Both parities because the first reduction (odd only) left lines at 1.024 / 1.088 MHz (k = 32, 34) at
    +43 dB as the MF 'top peaks' -- even-position lines are present at MF/HF ~6 dB below the odd ones
    (a datum for Caleb, not what the HF duty model predicts), so they are comb and must go too."""
    k = np.round(f / 32000.0)
    m = np.abs(f - k * 32000.0) <= 2000.0
    for s in (+8000.0, -8000.0):
        k2 = np.round((f - s) / 32000.0); m |= np.abs(f - s - k2 * 32000.0) <= 1500.0
    return m

def atsc_edge_hz(ch):
    if 2 <= ch <= 4:   return (54 + 6 * (ch - 2)) * 1e6
    if 5 <= ch <= 6:   return (76 + 6 * (ch - 5)) * 1e6
    if 7 <= ch <= 13:  return (174 + 6 * (ch - 7)) * 1e6
    return (470 + 6 * (ch - 14)) * 1e6
PILOT = 309_440.6

def reduce_dir(d):
    rows = [json.loads(l) for l in open(os.path.join(d, "scan.jsonl"))]
    meta = [r for r in rows if r["kind"] == "meta"][-1]
    caps = [r for r in rows if r["kind"] == "cap" and "median_dbp" in r and r["t"] >= meta["t"]]
    psds = {}
    for p in glob.glob(os.path.join(d, "psd_c*.npz")):
        z = np.load(p); cyc = int(os.path.basename(p)[5:9])
        psds[cyc] = {int(i): (float(fc), row) for i, fc, row in zip(z["idx"], z["fc"], z["db"])}
    out = []
    for r in caps:
        got = psds.get(r["cyc"], {}).get(r["i"])
        if got is None: continue
        fc, db = got; db = db.astype(np.float32); nfft = db.size; fs = r["rate_hz"]
        f = fc + np.fft.fftshift(np.fft.fftfreq(nfft, 1 / fs)); mid = nfft // 2
        valid = np.ones(nfft, bool); valid[mid - 3: mid + 4] = False
        e = int(nfft * 0.1); valid[:e] = False; valid[-e:] = False
        cm = comb_mask(f); v = valid & ~cm
        med = float(np.median(db[v]))
        rec = {"t": r["t"], "cyc": r["cyc"], "label": r["label"], "kind": r["kind_tag"], "fc": fc, "gain": r.get("gain_db"),
               "rms": r["rms"], "adc_peak": r["adc_peak"], "clip": r["clip_frac"], "direct": r["direct"],
               "median": med, "occ6": float(np.mean(db[v] > med + 6)), "occ12": float(np.mean(db[v] > med + 12)),
               "comb_line_over_median": float(np.median(db[valid & cm]) - med) if (valid & cm).any() else None,
               "comb_max_over_median": float(np.max(db[valid & cm]) - med) if (valid & cm).any() else None}
        dd = np.where(v, db, -np.inf); lm = (dd[1:-1] > dd[:-2]) & (dd[1:-1] >= dd[2:]) & (dd[1:-1] > med + 6)
        idx = np.nonzero(lm)[0] + 1; idx = idx[np.argsort(dd[idx])[::-1]][:5]
        rec["peaks"] = [[round(float(f[i])), round(float(db[i] - med), 1)] for i in idx]
        if r["kind_tag"].startswith("atsc:"):
            # the pilot window is searched with the comb MASK APPLIED: every ATSC pilot sits 5.44 or 21.44 kHz
            # above a 32 kHz multiple, so the +8 kHz sawtooth satellite lies 2.56 kHz from it, inside the +-5 kHz
            # window -- an unmasked search reported a comb satellite as the "pilot" in 5-10 % of captures
            # (149 of 2739 on BBG0, 612 of 5726 on NESDR1, found 2026-09-28 by the pilot_in_comb_mask check)
            ch = int(r["kind_tag"][5:]); pil = atsc_edge_hz(ch) + PILOT; w = (np.abs(f - pil) <= 5e3) & v
            j = int(np.argmax(np.where(w, db, -np.inf))); rec["pilot"] = round(float(db[j] - med), 1); rec["pilot_hz"] = round(float(f[j]))
            rec["pilot_in_comb_mask"] = bool(cm[j])   # must now be False by construction; kept as the check
        if r["kind_tag"] == "lf":
            w = (np.abs(f - 60000.0) <= 2e3) & valid; j = int(np.argmax(np.where(w, db, -np.inf))); rec["wwvb"] = round(float(db[j] - med), 1)
        out.append(rec)
    return {"dir": d, "serial": meta["serial"], "antenna": meta["antenna_claim"], "n": len(out), "caps": out}

def aggregate(groups):
    """groups: {name: [reduce_dir(...), ...]} -> {name: {serial: {label: stats}}}"""
    agg = {}
    for g, dirs in groups.items():
        for red in dirs:
            s = red["serial"]; bylab = {}
            for c in red["caps"]: bylab.setdefault(c["label"], []).append(c)
            for lab, cs in bylab.items():
                st = agg.setdefault(g, {}).setdefault(s, {}).setdefault(lab, {"n": 0, "median": [], "occ6": [], "pilot": [], "wwvb": [], "clip": [], "gain": set(), "peaks": {}, "comb": [], "kind": cs[0]["kind"]})
                st["n"] += len(cs)
                for c in cs:
                    st["median"].append(c["median"]); st["occ6"].append(c["occ6"]); st["clip"].append(c["clip"])
                    if c["gain"] is not None: st["gain"].add(c["gain"])
                    if "pilot" in c: st["pilot"].append(c["pilot"])
                    if "wwvb" in c: st["wwvb"].append(c["wwvb"])
                    if c["comb_line_over_median"] is not None: st["comb"].append(c["comb_line_over_median"])
                    for fhz, ov in c["peaks"][:3]:
                        key = int(round(fhz / 1000.0)); st["peaks"].setdefault(key, []).append(ov)
    def fin(st):
        pk = sorted(((len(v), k, float(np.median(v))) for k, v in st["peaks"].items()), reverse=True)[:3]
        return {"n": st["n"], "kind": st["kind"], "median_dbp": round(float(np.median(st["median"])), 1),
                "occ6": round(float(np.median(st["occ6"])), 3), "clip_median": float(np.median(st["clip"])),
                "gains": sorted(st["gain"]),
                "pilot_med": round(float(np.median(st["pilot"])), 1) if st["pilot"] else None,
                "pilot_p10": round(float(np.percentile(st["pilot"], 10)), 1) if st["pilot"] else None,
                "pilot_p90": round(float(np.percentile(st["pilot"], 90)), 1) if st["pilot"] else None,
                "pilot_avail6": round(float(np.mean(np.array(st["pilot"]) > 6)), 2) if st["pilot"] else None,
                "wwvb_med": round(float(np.median(st["wwvb"])), 1) if st["wwvb"] else None,
                "comb_line_med": round(float(np.median(st["comb"])), 1) if st["comb"] else None,
                "top_lines_kHz": [[k, n, round(m, 1)] for n, k, m in pk]}
    return {g: {s: {lab: fin(st) for lab, st in labs.items()} for s, labs in ser.items()} for g, ser in agg.items()}

def table(agg):
    groups = list(agg); serials = sorted({s for g in agg.values() for s in g})
    print("| tune | " + " | ".join(f"{s} {g}" for s in serials for g in groups) + " |")
    print("|---|" + "---|" * (len(serials) * len(groups)))
    labels = []
    for g in agg.values():
        for s in g.values():
            for lab in s:
                if lab not in labels: labels.append(lab)
    for lab in labels:
        cells = []
        for s in serials:
            for g in groups:
                st = agg.get(g, {}).get(s, {}).get(lab)
                if not st: cells.append("—"); continue
                if st["kind"].startswith("atsc"):
                    cells.append(f"pilot **{st['pilot_med']}** dB [{st['pilot_p10']}…{st['pilot_p90']}] avail {st['pilot_avail6']} (n {st['n']})")
                elif st["kind"] == "lf":
                    cells.append(f"60 kHz win {st['wwvb_med']} dB; floor {st['median_dbp']}; clip {st['clip_median']:.0e}; comb line +{st['comb_line_med']} (n {st['n']})")
                else:
                    tl = ", ".join(f"{k/1000:.3f} MHz +{m}" for k, n, m in st["top_lines_kHz"][:2])
                    cells.append(f"floor {st['median_dbp']} dB(P); occ6 {st['occ6']:.2f}; top {tl}; g {st['gains']}; clip {st['clip_median']:.0e}" + (f"; comb +{st['comb_line_med']}" if st["comb_line_med"] is not None and st["kind"] in ("mf", "hf") else "") + f" (n {st['n']})")
        print(f"| {lab} | " + " | ".join(cells) + " |")

def main():
    if sys.argv[1] == "--table":
        table(json.load(open(sys.argv[2]))["agg"]); return
    out = sys.argv[1]; groups = {}
    for spec in sys.argv[2:]:
        g, dirs = spec.split("=", 1); groups[g] = [reduce_dir(d) for d in dirs.split(",")]
        for red in groups[g]: print(f"  {g}: {red['dir']} {red['serial']} {red['n']} captures reduced", file=sys.stderr)
    agg = aggregate(groups)
    json.dump({"made": time.time(), "groups": {g: [{"dir": r["dir"], "serial": r["serial"], "antenna": r["antenna"], "n": r["n"]} for r in v] for g, v in groups.items()},
               "agg": agg, "caps": {g: [c for r in v for c in [dict(cc, serial=r["serial"]) for cc in r["caps"]]] for g, v in groups.items()}}, open(out, "w"))
    table(agg)

if __name__ == "__main__":
    main()
