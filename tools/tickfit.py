#!/usr/bin/env python3
"""8 ns vs 16 ns single-ramp ladders on the post-test folds, M from n ALONE (no free parameter)."""
import sys, io, contextlib, numpy as np
sys.path.insert(0, "/home/bob/tools"); import gridfold as G
def sinc_db(x): return 20*np.log10(abs(np.sin(np.pi*x)/(np.pi*x)) if abs(x) > 1e-9 else 1.0)
B = "/home/bob/survey_ch22_comb/posttests"
cases = [("190 MHz", 190.0e6, f"{B}/t190.0e6_g20.7/blk_00001.npy"),
         ("519 MHz", 519.0e6, f"{B}/t519.0e6_g20.7/blk_00001.npy"),
         ("700 MHz", 700.0e6, f"{B}/t700.0e6_g20.7/blk_00001.npy")]
FM8 = 4490.0
print("Single-ramp ladders with M from n alone; dB relative to the strongest FULL (integer) order.")
print("Orders in units of f_m8 = 4490 Hz; x.5 = subharmonic half-order (not produced by either single ramp).")
for lbl, fc, path in cases:
    G.NOM = 518309440.559 if fc == 519.0e6 else fc + 1e9
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): G.fold(path, fc=fc, binw=5.0)
    pk = {}
    for l in buf.getvalue().splitlines():
        if "apparent-RF phase" in l:
            pk[float(l.split("phase")[1].split("Hz")[0])] = float(l.split("+")[1].split("dB")[0])
    n = fc/32000.0; M8 = n*32000*8e-9; M16 = 2*M8
    top = max(pk, key=pk.get)
    # Label orders under EACH model's own best assignment. The LO offset is tens of Hz, so among
    # assignments that match the same peaks, prefer the one with the SMALLEST |offset| -- a tie-break on
    # peak count alone mislabelled 190 and 700 MHz by one order (offset ~4,500 Hz instead of ~10).
    def assign(fm_unit, M):
        cands = []
        for m_top in (int(np.floor(M)), int(np.ceil(M))):
            off = top - m_top*fm_unit; ords = {}
            for p, lv in pk.items():
                k = (p - off)/(fm_unit/2); kk = round(k)
                if abs(k - kk) < 0.08: ords[kk/2] = lv
            cands.append((len(ords), -abs(off), ords, off))
        cands.sort(reverse=True); return cands[0][2], cands[0][3]
    ords, off = assign(FM8, M8)
    print(f"   (8 ns labelling: LO offset {off:+.0f} Hz)")
    ref = max(v for k, v in ords.items() if float(k).is_integer())
    print(f"\n{lbl}: n={n:.0f}  M8={M8:.2f}  M16={M16:.2f}")
    print("   order   observed   8 ns ramp   16 ns ramp   8 ns resid")
    r8 = []
    for k in sorted(ords):
        obs = ords[k] - ref
        if float(k).is_integer():
            p8 = sinc_db(M8-k) - sinc_db(M8-round(M8)); r8.append(obs-p8); s8 = f"{p8:+7.1f}"; sr = f"{obs-p8:+.1f}"
        else:
            s8 = "   none"; sr = "(subharmonic)"
        p16 = sinc_db(M16-2*k) - sinc_db(M16-round(M16))
        print(f"   {k:5.1f}   {obs:+7.1f}    {s8}      {p16:+7.1f}     {sr}")
    print(f"   8 ns single ramp: {len(r8)} full orders, residual rms {np.sqrt(np.mean(np.square(r8))):.1f} dB")
    o16, off16 = assign(FM8/2, M16)                     # 16 ns model: unit f_m16 = f_m8/2, all orders integer
    ref16 = max(o16.values()); r16 = []
    for k in sorted(o16):
        kk = 2*k                                         # order in f_m16 units
        p16 = sinc_db(M16-kk) - sinc_db(M16-round(M16)); r16.append(o16[k]-ref16-p16)
    print(f"   16 ns single ramp under its own labelling (offset {off16:+.0f} Hz): {len(r16)} orders, residual rms {np.sqrt(np.mean(np.square(r16))):.1f} dB;  worst {max(r16, key=abs):+.1f} dB")
