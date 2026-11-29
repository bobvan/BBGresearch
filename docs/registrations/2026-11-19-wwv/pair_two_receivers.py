"""Pairs two series CSVs (series_wwv_carrier_rx.py --csv) minute by minute.  Written before any Friday data (Caleb, 2026-11-20).
usage: pair_two_receivers.py RSP.csv RTL.csv     A pair = the same UTC minute, both captures USED.  d = rtl - rsp (Hz)."""
import csv, sys, numpy as np
A = {r["utc"][:5]: r for r in csv.DictReader(open(sys.argv[1])) if r["used"] == "True"}
B = {r["utc"][:5]: r for r in csv.DictReader(open(sys.argv[2])) if r["used"] == "True"}
k = sorted(set(A) & set(B)); print(f"used: first {len(A)}, second {len(B)}, common minutes {len(k)}")
if len(k) >= 2:
    d = np.array([float(B[m]["carrier_mid_hz"]) - float(A[m]["carrier_mid_hz"]) for m in k]); se = d.std(ddof=1) / np.sqrt(len(d))
    for m, v in zip(k, d): print(f"  {m}  rsp {float(A[m]['carrier_mid_hz']):+.4f}  rtl {float(B[m]['carrier_mid_hz']):+.4f}  d {v:+.4f} Hz")
    print(f"PAIRS {len(d)}: mean d {d.mean():+.4f} Hz, sd {d.std(ddof=1):.4f} Hz, standard error {se:.4f} Hz, |mean|/se {abs(d.mean()) / se:.2f}")
