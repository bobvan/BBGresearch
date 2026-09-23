#!/usr/bin/env python3
r"""Measure every comb line individually and histogram its offset from n*32 kHz.

WHY LOOK INSTEAD OF FIT.  The two-parameter fit reports ONE intercept per block.
Across 62-63.5 MHz it returns intermediate values (176, 1014, 2019 Hz) with a fit
residual of ~470 Hz against 0.002 Hz on either plateau -- a factor of 200,000.
That is what a straight line through TWO sets of lines looks like, and the
intercept it reports is the weighted average of whatever mix it caught.  But that
is an inference from a summary statistic.  This measures each line separately and
shows the distribution, so two families appear as two peaks or they do not appear
at all.

THE OFFSET IS WRAPPED to (-16000, +16000] Hz -- half a comb spacing either side --
because a line's harmonic number cannot be determined independently of its
offset.  A family at +4395 Hz and one at -27605 Hz are the same measurement.  The
wrap is the honest representation of what a single tuning can know.

Blocks are checked for capture loss and the grid fit is gated before any line is
believed; a grid on the MIDPOINTS returns a negative discriminant and lines that
are noise wearing the right name.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combcompress as cc
from combrun import zp_spectrum, peak_at, COMB_HZ
from radiolock import radio
from x310cap import X310


def lines_at(r, fc, nfft, nsamp, half_lines=40, min_snr=8.0):
    r.set_freq_checked(fc, tol_hz=1e3)
    x, rep = r.capture(nsamp)
    if x is None or not rep["clean"]:
        return None, {"why": "capture not clean", "capture": rep}
    fca, rate = r.freq, r.rate
    Xc = np.fft.fftshift(np.fft.fft(np.asarray(x[:nfft], dtype=np.complex128)
                                    * np.hanning(nfft)))
    P = 20 * np.log10(np.abs(Xc) + 1e-20)
    del Xc
    binhz = rate / nfft
    g = cc.fit_grid(P, fca, rate, nfft)
    if g is None:
        del P
        return None, {"why": "no grid"}
    S, b0, nline, rms = g
    on, mid, non, nmid, _ = cc.on_and_mid(P, nfft, S, b0)
    del P
    disc = (on - mid) if (on is not None and mid is not None) else None
    if disc is None or disc < 6.0:
        return None, {"why": f"discriminant {disc}: grid not on the comb"}
    Pz, Lz, nz = zp_spectrum(x[:nfft])
    del x
    out = []
    for k in range(-half_lines, half_lines + 1):
        f0 = fca + (b0 + k * S) * binhz
        if not (fca - 0.45 * rate < f0 < fca + 0.45 * rate):
            continue
        # search a FULL half-spacing either side, so a line displaced by up to
        # 16 kHz is found wherever it actually is rather than only where a
        # zero-offset comb would put it
        pk = peak_at(Pz, Lz, nz, fca, rate, f0, 0.45 * COMB_HZ)
        if pk is None or pk["snr_db"] < min_snr:
            continue
        d = pk["hz"] - round(pk["hz"] / COMB_HZ) * COMB_HZ
        out.append({"hz": pk["hz"], "offset_hz": d, "snr_db": pk["snr_db"]})
    del Pz, Lz
    return out, {"fc": fca, "rate": rate, "n_grid_lines": int(nline),
                 "grid_resid_hz": rms * binhz, "discriminant_db": disc}


def show(offs, snrs, width=56):
    lo, hi = -COMB_HZ / 2, COMB_HZ / 2
    nb = 32
    hist, edges = np.histogram(offs, bins=nb, range=(lo, hi))
    top = hist.max() or 1
    for i, h in enumerate(hist):
        if not h:
            continue
        bar = "#" * max(1, int(round(width * h / top)))
        sel = (offs >= edges[i]) & (offs < edges[i + 1])
        print(f"     {edges[i]:+8.0f} .. {edges[i+1]:+8.0f} Hz  {bar} {h:3d}"
              f"   median SNR {np.median(snrs[sel]):.0f} dB")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--addr", default="addr=192.168.10.2")
    ap.add_argument("--freqs", default="59e6,63e6,66e6")
    ap.add_argument("--rate", type=float, default=4e6)
    ap.add_argument("--nfft", type=int, default=1 << 21)
    ap.add_argument("--capture-s", type=float, default=0.6)
    ap.add_argument("--subdev", default="Basic")
    ap.add_argument("--antenna", default="B")
    ap.add_argument("--min-snr", type=float, default=8.0)
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="combfamilies.jsonl")
    ap.add_argument("--who", default="caleb")
    ap.add_argument("--what", default="are there two comb line families?")
    a = ap.parse_args()

    nsamp = max(a.nfft, int(a.capture_s * a.rate))
    freqs = [float(v) for v in a.freqs.split(",")]
    print(f"  CONFIG DECLARED: {a.config!r} -- unverifiable by this script.")
    print(f"  {a.nfft/a.rate*1e3:.0f} ms analysed, lines above {a.min_snr:.0f} dB, "
          f"offsets wrapped to +-{COMB_HZ/2:.0f} Hz\n")

    with radio(a.who, a.what, resource=a.addr), open(a.out, "a") as fh:
        r = X310(a.addr, rate=a.rate, freq=freqs[0], gain_reduction=0.0,
                 subdev_match=a.subdev, antenna=a.antenna)
        try:
            for fc in freqs:
                got, meta = lines_at(r, fc, a.nfft, nsamp, min_snr=a.min_snr)
                fh.write(json.dumps({"t": time.time(), "fc_req": fc,
                                     "config": a.config, "meta": meta,
                                     "lines": got}) + "\n")
                fh.flush()
                if not got:
                    print(f"  == {fc/1e6:.3f} MHz: {meta.get('why')}\n")
                    continue
                o = np.array([v["offset_hz"] for v in got])
                s = np.array([v["snr_db"] for v in got])
                print(f"  == {meta['fc']/1e6:.3f} MHz: {len(got)} lines, "
                      f"grid resid {meta['grid_resid_hz']:.1f} Hz, "
                      f"discriminant {meta['discriminant_db']:.1f} dB ==")
                show(o, s)
                # a bimodal distribution is the claim; test it rather than eyeball it
                lo_m = o < 2200
                hi_m = ~lo_m
                if lo_m.sum() and hi_m.sum():
                    print(f"     TWO GROUPS: {lo_m.sum()} lines at "
                          f"{np.median(o[lo_m]):+.1f} Hz (median SNR "
                          f"{np.median(s[lo_m]):.0f} dB), {hi_m.sum()} at "
                          f"{np.median(o[hi_m]):+.1f} Hz (median SNR "
                          f"{np.median(s[hi_m]):.0f} dB)")
                else:
                    print(f"     ONE GROUP at {np.median(o):+.1f} Hz, "
                          f"sd {np.std(o):.1f} Hz")
                print()
        finally:
            r.close()
    print(f"  wrote {a.out}")


if __name__ == "__main__":
    main()
