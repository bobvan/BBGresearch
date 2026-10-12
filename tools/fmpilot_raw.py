#!/usr/bin/env python3
"""19 kHz FM stereo-pilot phase and frequency from nightscan RAW captures -- file-driven port of pilot_phase.py.

pilot_phase.py (MadHat, /home/bob/bbg, 2026-08-29; host-only until now) captured live and tracked two stations' pilots.
This takes the SAME analysis chain -- per 1 s block: full FFT -> per-station 262,144-bin slice -> ifft (brick-wall
channeliser) -> FM discriminator -> single-frequency DFT at 19 kHz -- and applies it to the u8 IQ raws nightscan keeps,
so the two-site runs can be analysed after the fact. nightscan's rate is 2.048 MS/s, which is pilot_phase's FS exactly,
so a 2.048 s capture gives two 1 s blocks.

Receiver-clock cancellation (pilot_phase's note): a true 19 kHz pilot appears at 19000*(1-eps) for a receiver whose
clock is off by eps, and eps is common to every station in ONE capture -- so pairwise pilot-frequency differences
within a capture are receiver-free, and the SAME station's pilot frequency at TWO sites differs by (eps_A - eps_B)
plus nothing from the transmitter.

Outputs per (capture, station): pilot SNR in dB against the local MPX noise 0.3-3 kHz away (pilot_phase's quality
figure), pilot frequency offset from 19,000 Hz in mHz from the inter-block phase advance (one-second baseline, so the
offset is unambiguous only within +-500 mHz = +-26 ppm; the FCC tolerance is +-2 Hz, pilot_phase saw -5.3 ppm), and the
pilot phase at the capture's first block, in cycles.

Usage: fmpilot_raw.py RUNDIR/<serial> --label "FM 99 MHz" --stations 98.7,99.5 [--cycles 0,20,40] [--min-snr 20]
"""
import sys, os, json, argparse
import numpy as np

FS = 2048000; M = 262144; PILOT = 19000.0; EDGE = 512

def chain(blk, offs):
    """One 1 s block (complex64, FS samples) -> per-station (snr_db, phase_rad, amp)."""
    S = np.fft.fft(blk)
    fs_ch = float(M)
    n_ch = np.arange(M - 2 * EDGE - 1, dtype=np.float64)
    mixp = np.exp(-2j * np.pi * PILOT * n_ch / fs_ch)
    out = []
    for o in offs:
        idx = (np.arange(-M // 2, M // 2) + int(round(o))) % FS
        ch = np.fft.ifft(np.fft.ifftshift(S[idx]))[EDGE:M - EDGE]
        mpx = np.angle(ch[1:] * np.conj(ch[:-1])).astype(np.float64); mpx -= mpx.mean()
        z = np.dot(mpx, mixp) / n_ch.size
        Sm = np.abs(np.fft.rfft(mpx * np.hanning(mpx.size))) ** 2
        fm = np.fft.rfftfreq(mpx.size, 1 / fs_ch)
        k = int(np.argmin(np.abs(fm - PILOT)))
        near = (np.abs(fm - PILOT) > 300) & (np.abs(fm - PILOT) < 3000)
        out.append((10 * np.log10(Sm[k] / np.median(Sm[near])), float(np.angle(z)), float(np.abs(z))))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir"); ap.add_argument("--label", required=True); ap.add_argument("--stations", required=True)
    ap.add_argument("--cycles", default=None); ap.add_argument("--min-snr", type=float, default=20.0)
    a = ap.parse_args()
    freqs = [float(s) * 1e6 for s in a.stations.split(",")]
    rows = [json.loads(l) for l in open(os.path.join(a.dir, "scan.jsonl"))]
    caps = [r for r in rows if r.get("kind") == "cap" and r.get("label") == a.label and (r.get("raw") or r.get("rep"))]
    if a.cycles: want = {int(c) for c in a.cycles.split(",")}; caps = [r for r in caps if r.get("cyc") in want]
    print(f"{os.path.basename(a.dir)} {a.label}: {len(caps)} raw captures; stations {a.stations} MHz")
    print(f"{'cyc':>4} {'t(UTC)':>12} {'fc MHz':>9} | " + " | ".join(f"{f/1e6:>6.1f}: snr_dB  f-19k_mHz  phase_cyc" for f in freqs))
    for r in caps:
        path = r.get("raw") or r.get("rep"); path = path if os.path.isabs(path) else os.path.join(a.dir, path)
        fc = float(r["fc_hz"]); offs = [f - fc for f in freqs]
        buf = np.fromfile(path, dtype=np.uint8)
        x = ((buf[0::2].astype(np.float32) - 127.5) + 1j * (buf[1::2].astype(np.float32) - 127.5)) / 127.5
        nblk = x.size // FS
        if nblk < 2: print(f"{r.get('cyc'):4d} too short ({x.size/FS:.2f} s)"); continue
        res = [chain(x[b * FS:(b + 1) * FS].astype(np.complex64), offs) for b in range(nblk)]
        import datetime as dt
        t = dt.datetime.fromtimestamp(r["t"], dt.timezone.utc).strftime("%H:%M:%S.%f")[:-3]
        cells = []
        for i, f in enumerate(freqs):
            snr = np.mean([res[b][i][0] for b in range(nblk)])
            dphi = np.angle(np.exp(1j * (res[1][i][1] - res[0][i][1])))      # phase advance over exactly 1 s of samples
            f_off_mhz = dphi / (2 * np.pi) * 1e3                                  # mHz, unambiguous to +-500
            ph0 = res[0][i][1] / (2 * np.pi)
            flag = "" if snr >= a.min_snr else " (weak)"
            cells.append(f"{snr:6.1f}  {f_off_mhz:+9.1f}  {ph0:+9.4f}{flag}")
        print(f"{r.get('cyc'):4d} {t:>12} {fc/1e6:9.3f} | " + " | ".join(cells))

if __name__ == "__main__":
    main()
