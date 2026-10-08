#!/usr/bin/env python3
"""RSPduo characterisation on the same footing as the dongles / Pluto / X310 boards (tools/x310uhf.py arithmetic):
  --mode term   : terminated floor, dBFS/Hz per tune and gain setting (input on a 50 ohm load)
  --mode conv   : known source (TimeHat SDP0 1.25 MHz -> pad B), line dBFS - injected dBm = conversion; floor via line SNR
  --mode floor  : SDP0 at 1 Hz (armed by the caller); floor referred through the newest conv record
Gain is a REDUCTION on this receiver: settings are (RFGR = LNA state 0..9, 0 = most gain; IFGR 20..59 dB, 20 = most gain).
Each setting's readback is recorded.  Median over segments (impulse-proof; /ln2 then gives the mean).  Tune 300 kHz above a line.
Usage: rspchar.py --mode term|conv|floor [--tunes MHz..] [--settings RFGR:IFGR ..] [--levels file]"""
import sys, os, time, json, math, glob, argparse
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--mode", choices=["term", "conv", "floor", "noise"], required=True)
ap.add_argument("--tunes", type=float, nargs="+", default=[161.25, 301.25, 521.25], help="MHz (lines for conv/floor)")
ap.add_argument("--settings", nargs="+", default=["0:50", "0:40", "0:30", "0:20"], help="RFGR:IFGR")
ap.add_argument("--levels", default=os.path.expanduser("~/caleb-x310/injected-levels-1p25M-20261006T005015Z.json"))
ap.add_argument("--antenna", default=None, help="default: the first listed antenna containing '50'")
ap.add_argument("--rate", type=float, default=2e6); ap.add_argument("--secs", type=float, default=0.5)
ap.add_argument("--out", default=os.path.expanduser("~/caleb-x310"))
a = ap.parse_args()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(1, os.path.expanduser("~/tools"))
import numpy as np, SoapySDR
from SoapySDR import SOAPY_SDR_RX
from radiolock import radio
from rspcap import Rsp
N = 4096; w = np.hanning(N); OFF = 0.3e6
LV = {float(k): v for k, v in json.load(open(a.levels))["levels_dbm"].items()} if a.mode in ("conv", "floor") else {}
conv = {}
if a.mode == "floor":
    ref = json.load(open(sorted(glob.glob(os.path.join(a.out, "rspchar-conv-*.json")))[-1]))
    conv = {(r["tune_mhz"], r["setting"]): r for r in ref["rows"]}
sets = [tuple(int(v) for v in s.split(":")) for s in a.settings]
rows = []; cond0 = None
with radio("caleb", "RSPduo characterisation %s" % a.mode, device="rspduo"):
    for t in a.tunes:
        fc = t * 1e6 + (OFF if a.mode in ("conv", "floor") else 0)
        ant = a.antenna
        if ant is None:
            d0 = SoapySDR.Device("driver=sdrplay"); ants = list(d0.listAntennas(SOAPY_SDR_RX, 0)); d0 = None
            ant = next((x for x in ants if "50" in x), ants[0])
        r = Rsp(rate=a.rate, freq=fc, antenna=ant, ifgr=sets[0][1], rfgr=sets[0][0])
        try:
            fs = r.rate; f = np.fft.fftshift(np.fft.fftfreq(N, 1 / fs))
            for rf, ifg in sets:
                r.set_rfgr(rf); r.set_ifgr(ifg); time.sleep(0.15)
                c = r.conditions(); cond0 = cond0 or c
                x, rep = r.capture(int(a.secs * fs))
                if x is None or not rep.get("clean", False):
                    print("  %8.2f RF%d IF%d NOT CLEAN" % (t, rf, ifg), flush=True); continue
                x = x[int(0.02 * fs):]; k = len(x) // N
                P = np.fft.fftshift(np.median(np.abs(np.fft.fft(x[:k * N].reshape(k, N) * w, axis=1)) ** 2, axis=0))
                mask = (np.abs(f) > 10e3) & (np.abs(f) < 0.7 * fs / 2)
                if a.mode in ("conv", "floor"):
                    for o in (-1.25e6, 1.25e6, 0.0): mask &= np.abs(f - (-OFF + o)) > 30e3
                pn = np.median(P[mask]) / math.log(2); pk = float(np.max(np.abs(x)))
                n0 = 10 * math.log10(pn / ((w ** 2).sum() * fs))      # dBFS/Hz
                row = {"tune_mhz": t, "setting": "%d:%d" % (rf, ifg), "rfgr_rb": c["rfgr_state"], "ifgr_rb": c["ifgr_db"],
                       "gain_overall_rb": c["gain_overall_db"], "freq_rb": c["freq_hz"], "peak": pk, "floor_dbfs_hz": n0}
                if a.mode == "noise":
                    dens = P / math.log(2) / ((w ** 2).sum() * fs); bands = []
                    for lo in np.arange(-fs / 2, fs / 2, 50e3):
                        m = (f >= lo) & (f < lo + 50e3) & (np.abs(f) > 15e3)
                        if m.sum() >= 8: bands.append((float((lo + 25e3) / (fs / 2)), 10 * math.log10(float(np.median(dens[m])))))
                    ctr = float(np.median([d for q, d in bands if abs(q) <= 0.1]))
                    row.update({"bands": bands, "centre_dbfs_hz": ctr})
                    edge = {lim: float(np.mean([d for q, d in bands if abs(abs(q) - lim) < 0.03])) - ctr for lim in (0.5, 0.6, 0.7, 0.75, 0.8, 0.9)}
                    row["edge_db"] = edge
                    print("  %8.2f MHz RF%d IF%d  centre %+.1f dBFS/Hz  peak %.4f  | rel @0.5 %+.1f 0.6 %+.1f 0.7 %+.1f 0.75 %+.1f 0.8 %+.1f 0.9 %+.1f" %
                          (t, rf, ifg, ctr, pk, edge[0.5], edge[0.6], edge[0.7], edge[0.75], edge[0.8], edge[0.9]), flush=True)
                elif a.mode == "term":
                    print("  %8.2f MHz RFGR %d IFGR %d (rb %s/%s, overall %.1f)  floor %+.1f dBFS/Hz  peak %.4f" %
                          (t, rf, ifg, c["rfgr_state"], c["ifgr_db"], c["gain_overall_db"], n0, pk), flush=True)
                elif a.mode == "floor":
                    cr = conv.get((t, row["setting"]))
                    if cr: row["floor_dbm_hz"] = n0 - cr["conv_db"]; row["nf_db"] = row["floor_dbm_hz"] + 174
                    print("  %8.2f RF%d IF%d  floor %s dBm/Hz  NF %s  (with comb %s)  peak %.4f" % (t, rf, ifg,
                          "%.1f" % row.get("floor_dbm_hz", float("nan")), "%.1f" % row.get("nf_db", float("nan")),
                          "%.1f" % cr["floor_dbm_hz"] if cr else "-", pk), flush=True)
                else:
                    win = np.abs(f + OFF) < 20e3; kk = int(np.flatnonzero(win)[np.argmax(P[win])]); pl = P[kk - 3:kk + 4].sum()
                    ldb = 10 * math.log10(pl / (w ** 2).sum() / N); snr = 10 * math.log10(pl / pn)
                    floor = LV[t] - snr - 10 * math.log10(fs / N)
                    row.update({"inj_dbm": LV[t], "line_dbfs": ldb, "conv_db": ldb - LV[t], "floor_dbm_hz": floor, "nf_db": floor + 174})
                    print("  %8.2f RF%d IF%d (overall %.1f)  line %+.2f dBFS  conv %+.2f dB  floor %.1f dBm/Hz  NF %.1f  peak %.4f" %
                          (t, rf, ifg, c["gain_overall_db"], ldb, ldb - LV[t], floor, floor + 174, pk), flush=True)
                rows.append(row)
        finally:
            r.close()
fn = os.path.join(a.out, "rspchar-%s-%s.json" % (a.mode, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())))
json.dump({"args": vars(a), "conditions": cond0, "rows": rows}, open(fn, "w"), indent=1, default=str); print("  saved", fn)
