#!/usr/bin/env python3
"""x310track_score -- score one x310track.py track: validity, carrier trueness, TDEV/ADEV against averaging time, and (for a
VOR candidate) its identity.  Survey, 2026-11-13.  FROZEN AND HASHED BEFORE ANY TRACK'S PHASE DATA IS READ
(plan: docs/papers/survey/x310-single-station-stability-plan.md, "Scoring").

INPUT   STEM.json (x310track's sidecar), STEM_seconds.jsonl, STEM_<name>_4k.c64, STEM_full2s.c64
RULES   (all fixed here; none is tuned on data)
  VALID  iff  report.clean  AND  sensors ref_locked true at start and end (lo_locked true where the board has an LO)
         AND  gain_verified present when a gain was requested  AND  max ADC peak < 0.4  AND  no sample at >= 0.98 full scale
         AND  the carrier is >= 20 dB over the local floor in 1 Hz.           An invalid track is scored and LABELLED invalid.
  DROP   block 0 (the stream's start-up transient).  A track with a gap is not clean, so it is never scored as valid; the
         time axis still comes from each block's n0, never from the sample count.
  PHASE  1. coarse frequency f0: FFT peak (parabolic) of the first 60 s of the 4 kS/s carrier, searched within +-1.5 kHz.
         2. mix f0 out; average coherently to 10 Hz (400 samples); unwrap.  REFUSE if any 10 Hz step exceeds 1 rad (the
            unwrap would then be unsafe), and say so.
         3. x(t) = phase / (2 pi f_carrier), seconds.
  TRUENESS  (f0 + the slope of the unwrapped phase) + the nominal mixing offset, against the carrier frequency GIVEN to the
         tool, in Hz and ppb.  It is the station's offset from that number, against the GNSS-disciplined reference.
  STABILITY overlapping ADEV and standard TDEV (allantools, phase data, rate 10 Hz) at tau = 0.1, 0.3, 1, 3, 10, 30, 100,
         300 s.  The number of terms is N - 2m (ADEV) with m = tau x 10.  A point with fewer than 10 terms is a BOUND.
         Nothing is removed first except what the estimators remove themselves (a constant frequency).
  LEVEL  the carrier's power over the median of the 4 kS/s spectrum, scaled to 1 Hz.
  VOR IDENTITY (only with --vor)
         a. 30 Hz amplitude modulation of the carrier: the envelope's 30 Hz line >= 10 dB over its neighbourhood.
         b. the 9960 Hz subcarrier: energy at 9960 +- 600 Hz in the envelope of the 2 s full-rate sample, >= 6 dB over the
            band beside it.
         c. the identifier: the envelope's 1020 Hz tone (in the 4 kS/s file; the 9960 Hz subcarrier folds to 1960 Hz there,
            clear of 1020), keyed power at 10 ms, Morse decoded.  A tone is present iff the 95th percentile of its keyed power
            is >= 10 dB over the mean power at 820/920/1120/1220 Hz.  IDENTIFIED iff a tone is present AND one string of 2-4
            letters is decoded at least 3 times AND it is at least half of all 2-4 letter decodes.  The letters are REPORTED; matching them to a station is done by a
            person against FAA data, not here.
         VOR-LIKE iff a and b.  "The station" may be named only if also IDENTIFIED.
OUTPUT  STEM_<name>_score.json and a printed summary.
usage: x310track_score.py STEM NAME [--vor]      |      x310track_score.py --selftest"""
import sys, json, os, hashlib
if "-h" in sys.argv or "--help" in sys.argv or len(sys.argv) < 2: print(__doc__); sys.exit(0)
import numpy as np
import allantools

TAUS = [0.1, 0.3, 1, 3, 10, 30, 100, 300]; FS10 = 10.0; MIN_TERMS = 10
MORSE = {".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F", "--.": "G", "....": "H", "..": "I", ".---": "J", "-.-": "K",
         ".-..": "L", "--": "M", "-.": "N", "---": "O", ".--.": "P", "--.-": "Q", ".-.": "R", "...": "S", "-": "T", "..-": "U", "...-": "V",
         ".--": "W", "-..-": "X", "-.--": "Y", "--..": "Z"}


def coarse_freq(z, fs):
    n = min(len(z), int(60 * fs)); w = np.hanning(n); X = np.abs(np.fft.fft(z[:n] * w)); f = np.fft.fftfreq(n, 1 / fs)
    m = np.abs(f) <= 1500; k = np.flatnonzero(m)[np.argmax(X[m])]; a, b, c = np.log(X[k - 1]), np.log(X[k]), np.log(X[(k + 1) % n])
    return float(f[k] + 0.5 * (a - c) / (a - 2 * b + c) * fs / n)


def phase_series(z, fs):
    """-> (f0, t at 10 Hz, unwrapped phase in rad, max step).  Raises ValueError when the unwrap is unsafe."""
    f0 = coarse_freq(z, fs); y = z * np.exp(-2j * np.pi * f0 * np.arange(len(z)) / fs); D = int(round(fs / FS10))
    v = y[: len(y) // D * D].reshape(-1, D).mean(axis=1); ph = np.unwrap(np.angle(v)); step = float(np.abs(np.diff(ph)).max()) if len(ph) > 1 else 0.0
    if step > 1.0: raise ValueError(f"unsafe unwrap: a 10 Hz phase step of {step:.2f} rad")
    return f0, np.arange(len(ph)) / FS10, ph, step


def stability(x_s):
    out = []
    for tau in TAUS:
        m = int(round(tau * FS10)); terms = len(x_s) - 2 * m
        if terms < 1: continue
        (_, ad, _, _) = allantools.oadev(x_s, rate=FS10, data_type="phase", taus=[tau]); (_, td, _, _) = allantools.tdev(x_s, rate=FS10, data_type="phase", taus=[tau])
        if len(ad) == 0 or len(td) == 0: continue
        out.append(dict(tau_s=tau, adev=float(ad[0]), tdev_s=float(td[0]), terms=int(terms), bound=bool(terms < MIN_TERMS)))
    return out


def level_db_1hz(z, fs):
    n = len(z) // int(fs) * int(fs); seg = z[:n].reshape(-1, int(fs)); w = np.hanning(int(fs)); P = np.mean(np.abs(np.fft.fft(seg * w, axis=1)) ** 2, axis=0)
    f = np.fft.fftfreq(int(fs), 1 / fs); m = np.abs(f) <= 1500
    return float(10 * np.log10(P[m].max() / np.median(P)))                      # 1 s segments: bins of 1 Hz (Hann, ~1.5 Hz noise bandwidth)


def tone_keying(env, fs, f_tone=1020.0):
    """Power of the f_tone component of the envelope in 10 ms steps (after removing the mean)."""
    e = env - np.mean(env); y = e * np.exp(-2j * np.pi * f_tone * np.arange(len(e)) / fs); D = int(round(0.01 * fs))
    return np.abs(y[: len(y) // D * D].reshape(-1, D).mean(axis=1)) ** 2


def morse_decode(p):
    """Keyed power at 10 ms -> list of decoded groups.  The threshold is midway (in log) between the 20th and 95th
    percentiles; a dot is the shortest common mark; a group ends at a space of >= 5 dots."""
    lo, hi = np.percentile(p, 20), np.percentile(p, 95)
    on = p > np.sqrt(lo * hi); d = np.diff(np.r_[0, on.astype(int), 0]); starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    marks = ends - starts
    if len(marks) < 6: return [], dict(reason="fewer than 6 marks")
    dot = float(np.median(marks[marks <= np.percentile(marks, 50)])); groups, cur, sym = [], "", ""
    for i in range(len(marks)):
        sym += "." if marks[i] < 2.0 * dot else "-"
        gap = (starts[i + 1] - ends[i]) if i + 1 < len(marks) else 10 ** 9
        if gap >= 2.0 * dot: cur += MORSE.get(sym, "?"); sym = ""
        if gap >= 5.0 * dot:
            groups.append(cur); cur = ""
    return groups, dict(dot_ms=dot * 10, marks=int(len(marks)))


def vor_checks(z4k, fs4k, full, fs_full, f_off_full):
    env = np.abs(z4k); n = len(env) // int(fs4k) * int(fs4k); seg = (env[:n] - env[:n].mean()).reshape(-1, int(fs4k)); w = np.hanning(int(fs4k))
    P = np.mean(np.abs(np.fft.rfft(seg * w, axis=1)) ** 2, axis=0)                 # 1 Hz bins
    am30 = float(10 * np.log10(P[29:32].max() / np.median(np.r_[P[15:27], P[34:46]])))
    y = full * np.exp(-2j * np.pi * f_off_full * np.arange(len(full)) / fs_full); D = int(round(fs_full / 50e3)); v = np.abs(y[: len(y) // D * D].reshape(-1, D).mean(axis=1))
    fs_e = fs_full / D; E = np.abs(np.fft.rfft((v - v.mean()) * np.hanning(len(v)))) ** 2; fe = np.fft.rfftfreq(len(v), 1 / fs_e)
    inb = E[(fe > 9360) & (fe < 10560)].mean(); side = np.r_[E[(fe > 7500) & (fe < 8700)], E[(fe > 11200) & (fe < 12400)]].mean()
    sub = float(10 * np.log10(inb / side))
    from collections import Counter
    k1020 = tone_keying(env, fs4k); ref = np.median([tone_keying(env, fs4k, f).mean() for f in (820.0, 920.0, 1120.0, 1220.0)])
    tone_db = float(10 * np.log10(np.percentile(k1020, 95) / ref))               # the keyed tone against the same statistic's level beside it
    if tone_db >= 10.0:
        groups, info = morse_decode(np.convolve(k1020, np.ones(3) / 3, mode="same"))
    else:
        groups, info = [], dict(reason="no 1020 Hz tone (its 95th-percentile power is under 10 dB over the neighbouring frequencies' mean)")
    good = [g for g in groups if 2 <= len(g) <= 4 and "?" not in g]; c = Counter(good); top = c.most_common(1)
    idok = bool(top and top[0][1] >= 3 and top[0][1] >= 0.5 * len(good))
    ident = dict(tone_1020_db=round(tone_db, 1), decoded_groups=groups[:60], counts=dict(c.most_common(5)), info=info,
                 identified=idok, letters=(top[0][0] if idok else None))
    return dict(am_30hz_db=round(am30, 1), subcarrier_9960_db=round(sub, 1), vor_like=bool(am30 >= 10 and sub >= 6), ident=ident)


def score(stem, name, vor):
    side = json.load(open(stem + ".json")); secs = [json.loads(l) for l in open(stem + "_seconds.jsonl")]
    fs = side["out_rate_hz"]; fc_car = side["carriers_hz"][name]; z = np.fromfile(f"{stem}_{name}_4k.c64", np.complex64)
    n_out = [s.get("n_out", int(side["rate_hz"] * side["block_s"] / side["dec"])) for s in secs]; z = z[n_out[0]:]            # DROP block 0
    rep = side["report"]; s0, s1 = side["sensors_start"], side["sensors_end"]; lo_ok = all(str(s.get("lo_locked")).lower() in ("true", "n/a (keyerror)", "n/a (runtimeerror)") or str(s.get("lo_locked")).startswith("n/a") for s in (s0, s1))
    pk = max(s["adc_peak"] for s in secs); fsf = max(s["full_scale_frac"] for s in secs); lvl = level_db_1hz(z, fs)
    checks = dict(clean=bool(rep["clean"]), ref_locked=all(str(s.get("ref_locked")).lower() == "true" for s in (s0, s1)), lo_locked=bool(lo_ok),
                  gain_verified=bool(side.get("gain_requested_db") is None or side.get("gain_verified")), adc_peak_ok=bool(pk < 0.4), no_full_scale=bool(fsf == 0.0),
                  carrier_20db=bool(lvl >= 20.0))
    out = dict(stem=os.path.basename(stem), name=name, carrier_hz=fc_car, scorer_sha256=hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
               tool_sha256=side.get("sha256"), checks=checks, valid=bool(all(checks.values())), adc_peak_max=pk, level_db_1hz=round(lvl, 1),
               duration_s=len(z) / fs, gaps=rep.get("gaps", []))
    try:
        f0, t, ph, step = phase_series(z, fs)
        slope = float(np.polyfit(t, ph, 1)[0] / (2 * np.pi)); off = f0 + slope                                            # Hz, from the frequency given to the tool
        out.update(offset_hz=round(off, 4), offset_ppb=round(off / fc_car * 1e9, 3), max_10hz_phase_step_rad=round(step, 3),
                   stability=stability(ph / (2 * np.pi * fc_car)))
    except ValueError as e:
        out.update(phase_error=str(e), stability=[])
    if vor:
        full = np.fromfile(f"{stem}_full2s.c64", np.complex64); out["vor"] = vor_checks(z, fs, full, side["rate_hz"], side["offsets_hz"][name])
    json.dump(out, open(f"{stem}_{name}_score.json", "w"), indent=1)
    print(f"{out['stem']} {name}: VALID {out['valid']} {checks}  level {out['level_db_1hz']} dB/1 Hz  ADC peak {pk:.4f}")
    if "offset_hz" in out: print(f"   offset {out['offset_hz']:+.3f} Hz ({out['offset_ppb']:+.2f} ppb) from {fc_car/1e6:.6f} MHz; max 10 Hz phase step {out['max_10hz_phase_step_rad']} rad")
    else: print("   PHASE NOT SCORED:", out["phase_error"])
    for r in out["stability"]: print(f"   tau {r['tau_s']:>5} s  TDEV {r['tdev_s']*1e9:10.4f} ns  ADEV {r['adev']:.3e}  terms {r['terms']}{'  (BOUND: < 10 terms)' if r['bound'] else ''}")
    if vor: v = out["vor"]; print(f"   VOR: 30 Hz AM {v['am_30hz_db']} dB, 9960 Hz subcarrier {v['subcarrier_9960_db']} dB -> VOR-like {v['vor_like']}; identifier {v['ident']['letters']} (counts {v['ident']['counts']}, {v['ident']['info']})")
    return out


def selftest():
    rng = np.random.default_rng(5); fs = 4000.0; T = 400; n = int(fs * T); t = np.arange(n) / fs; fcar = 114.55e6
    # (a) white phase noise of known size on a carrier 3.21 Hz off: frequency recovered; TDEV(0.1 s) = the 10 Hz phase sd
    sd4k = 0.05; z = np.exp(1j * (2 * np.pi * 3.21 * t + sd4k * rng.standard_normal(n))).astype(np.complex64)
    f0, tt, ph, step = phase_series(z, fs); off = f0 + np.polyfit(tt, ph, 1)[0] / (2 * np.pi); st = stability(ph / (2 * np.pi * fcar))
    want = sd4k / np.sqrt(400) / (2 * np.pi * fcar); t01 = [r for r in st if r["tau_s"] == 0.1][0]["tdev_s"]; t10 = [r for r in st if r["tau_s"] == 10][0]["tdev_s"]
    assert abs(off - 3.21) < 1e-4 and 0.85 < t01 / want < 1.15 and 0.07 < t10 / t01 < 0.14, (off, t01 / want, t10 / t01)   # white PM: TDEV falls as tau^-1/2
    assert [r for r in st if r["tau_s"] == 100][0]["bound"] is False and not any(r["tau_s"] == 300 for r in st)            # 400 s cannot give 300 s
    # (b) a random-walk-frequency clock must NOT average down: TDEV(10 s) > TDEV(0.1 s)
    fr = np.cumsum(rng.standard_normal(n)) * 2e-4; z = np.exp(1j * 2 * np.pi * np.cumsum(fr) / fs).astype(np.complex64)
    _, _, ph, _ = phase_series(z, fs); st = stability(ph / (2 * np.pi * fcar)); d = {r["tau_s"]: r["tdev_s"] for r in st}
    assert d[10] > 3 * d[0.1], d
    # (c) an unsafe unwrap is refused, not scored
    z = np.exp(1j * 3.0 * rng.standard_normal(n)).astype(np.complex64)
    try: phase_series(z, fs); ok = False
    except ValueError: ok = True
    assert ok, "noise was unwrapped and scored"
    # (d) a synthetic VOR: 30 Hz AM, a 9960 Hz FM subcarrier, and the identifier "DPA" keyed at 1020 Hz every 8 s -> VOR-like, DPA
    fsf = 1e6; nf = int(2 * fsf); tf = np.arange(nf) / fsf; foff = -295000.0

    def vor_env(tv, ident=True):
        key = np.zeros(len(tv)); unit = 0.1; code = {"D": "-..", "P": ".--.", "A": ".-"}; p = 0.5
        while ident and p < tv[-1] - 6:
            q = p
            for ch in "DPA":
                for sy in code[ch]:
                    L = unit * (3 if sy == "-" else 1); key[(tv >= q) & (tv < q + L)] = 1; q += L + unit
                q += 2 * unit
            p += 8.0
        return 1 + 0.3 * np.cos(2 * np.pi * 30 * tv) + 0.3 * np.cos(2 * np.pi * 9960 * tv + 16 * np.sin(2 * np.pi * 30 * tv)) + 0.1 * key * np.cos(2 * np.pi * 1020 * tv)
    full = (vor_env(tf) * np.exp(2j * np.pi * foff * tf) + 0.02 * (rng.standard_normal(nf) + 1j * rng.standard_normal(nf))).astype(np.complex64)
    t4 = np.arange(int(fs * 120)) / fs; e4 = 1 + 0.3 * np.cos(2 * np.pi * 30 * t4) + (vor_env(t4) - 1 - 0.3 * np.cos(2 * np.pi * 30 * t4) - 0.3 * np.cos(2 * np.pi * 9960 * t4 + 16 * np.sin(2 * np.pi * 30 * t4)))
    z4 = (e4 * np.exp(1j * 0.3) + 0.01 * (rng.standard_normal(len(t4)) + 1j * rng.standard_normal(len(t4)))).astype(np.complex64)
    v = vor_checks(z4, fs, full, fsf, foff)
    assert v["vor_like"] and v["ident"]["identified"] and v["ident"]["letters"] == "DPA", v
    # (e) a bare carrier is NOT VOR-like and has no identifier
    v0 = vor_checks((np.exp(1j * 0.3) + 0.01 * (rng.standard_normal(len(t4)) + 1j * rng.standard_normal(len(t4)))).astype(np.complex64), fs,
                    (np.exp(2j * np.pi * foff * tf) + 0.02 * (rng.standard_normal(nf) + 1j * rng.standard_normal(nf))).astype(np.complex64), fsf, foff)
    assert not v0["vor_like"] and not v0["ident"]["identified"], v0
    print(f"selftest: (a) offset {off:.5f} Hz (truth 3.21), TDEV(0.1 s)/expected {t01 / want:.3f}, TDEV(10)/TDEV(0.1) {t10 / t01:.3f} (white PM: 0.1)  "
          f"(b) random-walk FM does not average down  (c) unsafe unwrap refused  (d) synthetic VOR: 30 Hz {v['am_30hz_db']} dB, 9960 {v['subcarrier_9960_db']} dB, ident {v['ident']['letters']} (tone {v['ident']['tone_1020_db']} dB)  (e) bare carrier: tone {v0['ident']['tone_1020_db']} dB, rejected   PASS")


if __name__ == "__main__":
    if sys.argv[1] == "--selftest": selftest(); sys.exit(0)
    score(sys.argv[1], sys.argv[2], "--vor" in sys.argv)
