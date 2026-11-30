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
  AMENDMENTS (2026-11-13, written AFTER the 60 s shakedown of 114.55 MHz was scored and its spectrum looked at, and BEFORE any
         of the 30-minute tracks was opened; reasons in NOTES/x310track-20261113/AMENDMENT-1.md):
         1. unwrap at 100 Hz when the carrier is >= 32 dB in 1 Hz (the shakedown carried a ~0.5 Hz, ~2 rad phase swing that a
            10 Hz unwrap refuses);  2. modulation is read from the coherent amplitude, not the envelope;  3. the identifier is
            decoded after FOLDING at its own repetition period;  4. the 9960 Hz subcarrier is tested only where a track carries
            it as extra carriers (<name>_subhi, <name>_sublo) and is otherwise NOT TESTED.
         The rules below are as first frozen except where an amendment says otherwise.
  PHASE  1. coarse frequency f0: FFT peak (parabolic) of the first 60 s of the 4 kS/s carrier, searched within +-1.5 kHz.
         2. mix f0 out; average coherently to 10 Hz (400 samples); unwrap.  REFUSE if any 10 Hz step exceeds 1 rad (the
            unwrap would then be unsafe), and say so.
         3. x(t) = phase / (2 pi f_carrier), seconds.
  TRUENESS  (f0 + the slope of the unwrapped phase) + the nominal mixing offset, against the carrier frequency GIVEN to the
         tool, in Hz and ppb.  It is the station's offset from that number, against the GNSS-disciplined reference.
  STABILITY overlapping ADEV and standard TDEV (allantools, phase data, rate 10 Hz) at tau = 0.1, 0.3, 1, 3, 10, 30, 100,
         300 s (and, by AMENDMENT 3, 1000 and 3000 s where a track is long enough).  The number of terms is N - 2m (ADEV) with m = tau x 10.  A point with fewer than 10 terms is a BOUND.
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
usage: x310track_score.py STEM NAME [--vor] [--skip-fades]      |      x310track_score.py --selftest"""
import sys, json, os, hashlib
if "-h" in sys.argv or "--help" in sys.argv or len(sys.argv) < 2: print(__doc__); sys.exit(0)
import numpy as np
import allantools

TAUS = [0.1, 0.3, 1, 3, 10, 30, 100, 300, 1000, 3000]; FS10 = 10.0; MIN_TERMS = 10
# 1000 and 3000 s were added 2026-11-15 (AMENDMENT 3) for the two-hour tracks, before any was opened.
MORSE = {".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F", "--.": "G", "....": "H", "..": "I", ".---": "J", "-.-": "K",
         ".-..": "L", "--": "M", "-.": "N", "---": "O", ".--.": "P", "--.-": "Q", ".-.": "R", "...": "S", "-": "T", "..-": "U", "...-": "V",
         ".--": "W", "-..-": "X", "-.--": "Y", "--..": "Z"}


def coarse_freq(z, fs):
    n = min(len(z), int(60 * fs)); w = np.hanning(n); X = np.abs(np.fft.fft(z[:n] * w)); f = np.fft.fftfreq(n, 1 / fs)
    m = np.abs(f) <= 1500; k = np.flatnonzero(m)[np.argmax(X[m])]; a, b, c = np.log(X[k - 1]), np.log(X[k]), np.log(X[(k + 1) % n])
    return float(f[k] + 0.5 * (a - c) / (a - 2 * b + c) * fs / n)


def phase_series(z, fs, level_db=None):
    """-> (f0, t at 10 Hz, unwrapped phase at 10 Hz in rad, max step, unwrap rate R, phase at R).  Raises ValueError when the
    unwrap is unsafe.  AMENDMENT 1: with the carrier >= 32 dB over the floor in 1 Hz, the phase is unwrapped at R = 100 Hz
    (limit 1.5 rad per step) and then averaged to 10 Hz; below that, at 10 Hz (limit 1 rad) as first frozen."""
    f0 = coarse_freq(z, fs); y = z * np.exp(-2j * np.pi * f0 * np.arange(len(z)) / fs)
    R = 100.0 if (level_db is not None and level_db >= 32.0) else FS10; lim = 1.5 if R > FS10 else 1.0; D = int(round(fs / R))
    v = y[: len(y) // D * D].reshape(-1, D).mean(axis=1); phR = np.unwrap(np.angle(v)); step = float(np.abs(np.diff(phR)).max()) if len(phR) > 1 else 0.0
    if step > lim: raise ValueError(f"unsafe unwrap: a {R:.0f} Hz phase step of {step:.2f} rad (limit {lim})")
    k = int(round(R / FS10)); ph = phR[: len(phR) // k * k].reshape(-1, k).mean(axis=1)
    return f0, np.arange(len(ph)) / FS10, ph, step, R, phR


def stability(x_s):
    out = []
    for tau in TAUS:
        m = int(round(tau * FS10)); terms = len(x_s) - 2 * m
        if terms < 1 or len(x_s) < 3 * m + 2: continue                             # TDEV needs 3m + 1 points
        (_, ad, _, _) = allantools.oadev(x_s, rate=FS10, data_type="phase", taus=[tau]); (_, td, _, _) = allantools.tdev(x_s, rate=FS10, data_type="phase", taus=[tau])
        if len(ad) == 0 or len(td) == 0: continue
        out.append(dict(tau_s=tau, adev=float(ad[0]), tdev_s=float(td[0]), terms=int(terms), bound=bool(terms < MIN_TERMS)))
    return out


def level_db_1hz(z, fs):
    n = len(z) // int(fs) * int(fs); seg = z[:n].reshape(-1, int(fs)); w = np.hanning(int(fs)); P = np.mean(np.abs(np.fft.fft(seg * w, axis=1)) ** 2, axis=0)
    f = np.fft.fftfreq(int(fs), 1 / fs); m = np.abs(f) <= 1500
    return float(10 * np.log10(P[m].max() / np.median(P)))                      # 1 s segments: bins of 1 Hz (Hann, ~1.5 Hz noise bandwidth)


def tone_keying(amp, fs, f_tone=1020.0):
    """Power of the f_tone component of an amplitude signal in 10 ms steps (after removing the mean)."""
    e = amp - np.mean(amp); y = e * np.exp(-2j * np.pi * f_tone * np.arange(len(e)) / fs); D = int(round(0.01 * fs))
    return np.abs(y[: len(y) // D * D].reshape(-1, D).mean(axis=1)) ** 2


def morse_decode(p):
    """Keyed power at 10 ms -> (groups, info).  The threshold is midway (in log) between the 20th and 95th percentiles; a
    dot is the shortest common mark; a group ends at a space of >= 5 dots."""
    lo, hi = np.percentile(p, 20), np.percentile(p, 95)
    on = p > np.sqrt(max(lo, 1e-30) * hi); d = np.diff(np.r_[0, on.astype(int), 0]); starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    marks = ends - starts
    if len(marks) < 3: return [], dict(reason="fewer than 3 marks")
    dot = float(np.median(marks[marks <= np.percentile(marks, 50)])); groups, cur, sym = [], "", ""
    for i in range(len(marks)):
        sym += "." if marks[i] < 2.0 * dot else "-"
        gap = (starts[i + 1] - ends[i]) if i + 1 < len(marks) else 10 ** 9
        if gap >= 2.0 * dot: cur += MORSE.get(sym, "?"); sym = ""
        if gap >= 5.0 * dot:
            groups.append(cur); cur = ""
    return groups, dict(dot_ms=dot * 10, marks=int(len(marks)))


def coherent_amplitude(z, fs, f0, phR, R):
    """AMENDMENT 2: the carrier's in-phase amplitude, using the tracked phase as the reference.  An envelope (abs) loses most
    of a weak modulation to noise once the carrier is not far above the noise in the band used; this does not."""
    t = np.arange(len(z)) / fs; tr = (np.arange(len(phR)) + 0.5) / R
    return np.real(z * np.exp(-1j * (2 * np.pi * f0 * t + np.interp(t, tr, phR)))).astype(np.float64)


def fold_ident(p, dt=0.01):
    """AMENDMENT 3: a VOR repeats its identifier every several seconds, so the keyed 1020 Hz power is FOLDED at its own
    repetition period before decoding.  Period search by epoch folding: for each trial period from 5 to 35 s (steps of
    one 30 ms bin of drift over the record), fold into 30 ms bins and take the profile's variance in units of what noise
    alone gives (a reduced chi-square).  A period is FOUND iff the best trial stands >= 12 robust sd above the trials'
    median; the shortest trial within 30 % of the best excess is taken (a multiple of the true period scores about the same).
    IDENTIFIED (in vor_checks) iff a period is found AND the marks stand >= 5 sd of the folded noise AND the cycle
    decodes to 2-4 letters with no unknown symbol.  -> dict(found, period_s, fold_sd, contrast_sd, letters, groups)."""
    n = len(p); T = n * dt; b = 0.03
    if T < 60: return dict(found=False, reason="record too short to find a repetition period")
    tt = np.arange(n) * dt; vp = float(np.var(p)); trials = []; P = 5.0
    while P <= 35.0:
        nb = int(round(P / b)); idx = np.floor((tt % P) / P * nb).astype(int) % nb; cnt = np.bincount(idx, minlength=nb)
        prof = np.bincount(idx, weights=p, minlength=nb) / np.maximum(cnt, 1)
        trials.append((P, float(np.var(prof) / (vp / max(cnt.mean(), 1.0))), nb)); P *= 1 + b / T
    S = np.array([x[1] for x in trials]); med = np.median(S); sdr = 1.4826 * np.median(np.abs(S - med)); zmax = float((S.max() - med) / sdr) if sdr > 0 else 0.0
    if zmax < 12.0: return dict(found=False, reason=f"no repeating keyed tone (best folded period {zmax:.1f} robust sd over the trials, need 12)", fold_sd=round(zmax, 1))
    k = int(np.flatnonzero((S - med) >= 0.7 * (S.max() - med))[0])
    while k + 1 < len(S) and S[k + 1] > S[k]: k += 1                             # climb to that peak's top
    best = None
    for P in trials[k][0] * (1 + np.linspace(-1.5, 1.5, 61) * b / T):            # refine: the marks must not smear over the record
        nb = int(round(P / dt)); idx = np.floor((tt % P) / P * nb).astype(int) % nb
        prof = np.bincount(idx, weights=p, minlength=nb) / np.maximum(np.bincount(idx, minlength=nb), 1)
        v_ = float(np.var(np.convolve(prof, np.ones(3) / 3, mode="same")))
        if best is None or v_ > best[0]: best = (v_, P, prof)
    _, P, prof = best
    prof = np.convolve(np.r_[prof[-2:], prof, prof[:2]], np.ones(5) / 5, mode="valid")
    start = int(np.argmin(np.convolve(np.r_[prof, prof], np.ones(max(3, len(prof) // 5)), mode="valid")[: len(prof)]))   # begin in the longest quiet stretch
    prof = np.roll(prof, -start); q = max(3, len(prof) // 5); floor = float(np.median(prof[:q])); nsd = float(np.std(prof[:q]))   # the quiet stretch: floor and its noise
    sig = prof - floor; contrast = float(np.percentile(sig, 95) / nsd) if nsd > 0 else 0.0                                       # mark height in units of the folded noise
    groups, info = morse_decode_folded(sig, np.percentile(sig, 95)); letters = "".join(groups)
    return dict(found=True, period_s=round(float(P), 3), fold_sd=round(zmax, 1), contrast_sd=round(contrast, 1), groups=groups, letters=letters, info=info)


def morse_decode_folded(sig, top):
    """Decode ONE folded cycle (floor already removed).  On = above half the mark height; marks or gaps shorter than 30 ms
    are noise and are merged away; a dot is the median of the shorter half of the marks; letters split at >= 2 dots of
    space, and everything in the cycle is one identifier."""
    on = (sig > 0.5 * top).astype(int)
    for want in (1, 0):                                                          # fill gaps < 30 ms, then drop marks < 30 ms
        d = np.diff(np.r_[1 - want, on, 1 - want]) if want else np.diff(np.r_[1, on, 1])
        st, en = (np.flatnonzero(d == -1), np.flatnonzero(d == 1)) if want else (np.flatnonzero(d == 1), np.flatnonzero(d == -1))
        for a_, b_ in zip(st, en):
            if b_ - a_ < 3 and a_ > 0 and b_ < len(on): on[a_:b_] = want
    d = np.diff(np.r_[0, on, 0]); starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1); marks = ends - starts
    if len(marks) < 2: return [], dict(reason="fewer than 2 marks in the folded cycle")
    dot = float(np.median(np.sort(marks)[: max(1, (len(marks) + 1) // 2)])); out, sym = "", ""
    for i in range(len(marks)):
        sym += "." if marks[i] < 2.0 * dot else "-"
        gap = (starts[i + 1] - ends[i]) if i + 1 < len(marks) else 10 ** 9
        if gap >= 2.0 * dot: out += MORSE.get(sym, "?"); sym = ""
    return [out], dict(dot_ms=dot * 10, marks=int(len(marks)))


def band_excess_db(zsub, fs):
    """Power within +-600 Hz of a subcarrier track's centre over the power at 800-1800 Hz from it."""
    n = len(zsub) // int(fs) * int(fs); seg = zsub[:n].reshape(-1, int(fs)); P = np.mean(np.abs(np.fft.fft(seg * np.hanning(int(fs)), axis=1)) ** 2, axis=0)
    f = np.abs(np.fft.fftfreq(int(fs), 1 / fs)); return float(10 * np.log10(P[f <= 600].mean() / P[(f >= 800) & (f <= 1800)].mean()))


def vor_checks(z4k, fs4k, f0, phR, R, subs=None):
    """a. 30 Hz AM on the coherent amplitude; b. the 9960 Hz subcarrier, ONLY where the track carried it as extra carriers
    (AMENDMENT 4: the first frozen envelope test cannot work below 0 dB in its 25 kHz band, so a track without subcarrier
    entries reports NOT TESTED, never absent); c. the identifier by folding."""
    amp = coherent_amplitude(z4k, fs4k, f0, phR, R); n = len(amp) // int(fs4k) * int(fs4k); seg = (amp[:n] - amp[:n].mean()).reshape(-1, int(fs4k)); w = np.hanning(int(fs4k))
    P = np.mean(np.abs(np.fft.rfft(seg * w, axis=1)) ** 2, axis=0)                 # 1 Hz bins
    am30 = float(10 * np.log10(P[29:32].max() / np.median(np.r_[P[15:27], P[34:46]])))
    if subs:
        ex = {k: round(band_excess_db(v, fs4k), 1) for k, v in subs.items()}; sub = dict(tested=True, excess_db=ex, present=bool(all(v >= 0.5 for v in ex.values())))       # 0.5 dB: a -16.5 dBc subcarrier under a ~40 dB-Hz carrier adds ~0.9 dB; noise alone reads 0.0 +- 0.05
    else: sub = dict(tested=False, present=None)
    idt = fold_ident(tone_keying(amp, fs4k)); L = idt.get("letters", "")
    idt["identified"] = bool(idt.get("found") and idt.get("contrast_sd", 0) >= 5.0 and 2 <= len(L) <= 4 and "?" not in L)
    return dict(am_30hz_db=round(am30, 1), subcarrier_9960=sub, vor_like=bool(am30 >= 10 and sub["present"] is not False),
                vor_like_basis=("30 Hz AM and the 9960 Hz subcarrier" if sub["tested"] else "30 Hz AM only; subcarrier NOT TESTED in this track"), ident=idt)


def fade_runs(z, fs, f0, min_run_s=30.0, guard_s=1.0, R=100.0, lim=1.5):
    """AMENDMENT 2 (POST HOC: written after the 30-minute track of 114.55 MHz was seen to be valid but unscorable, its phase
    flipping in a few short bursts of fading).  Cut the record at every R-Hz phase step over lim, drop guard_s either side,
    keep runs of at least min_run_s.  -> list of (i0, i1) in R-Hz samples, the R-Hz complex series, and the unwrapped phase
    (NaN outside the runs)."""
    y = z * np.exp(-2j * np.pi * f0 * np.arange(len(z)) / fs); D = int(round(fs / R)); v = y[: len(y) // D * D].reshape(-1, D).mean(axis=1)
    bad = np.zeros(len(v), bool); k = np.flatnonzero(np.abs(np.angle(v[1:] * np.conj(v[:-1]))) > lim) + 1; g = int(guard_s * R)
    for i in k: bad[max(0, i - g): i + g] = True
    d = np.diff(np.r_[1, bad.astype(int), 1]); st, en = np.flatnonzero(d == -1), np.flatnonzero(d == 1)
    runs = [(int(a_), int(b_)) for a_, b_ in zip(st, en) if (b_ - a_) / R >= min_run_s]; ph = np.full(len(v), np.nan)
    for a_, b_ in runs: ph[a_:b_] = np.unwrap(np.angle(v[a_:b_]))
    return runs, v, ph, int(len(k))


def stability_runs(runs, ph, R, fc):
    """Overlapping ADEV and TDEV pooled over the runs: each run is scored alone at 10 Hz, and the variances are averaged
    with the number of terms as weight.  A tau is reported only from runs at least 4 tau long."""
    k = int(round(R / FS10)); acc = {}
    for a_, b_ in runs:
        x = ph[a_:b_]; x = x[: len(x) // k * k].reshape(-1, k).mean(axis=1) / (2 * np.pi * fc)
        for r in stability(x):
            if len(x) / FS10 < 4 * r["tau_s"]: continue
            c = acc.setdefault(r["tau_s"], [0.0, 0.0, 0, 0]); c[0] += r["adev"] ** 2 * r["terms"]; c[1] += r["tdev_s"] ** 2 * r["terms"]; c[2] += r["terms"]; c[3] += 1
    return [dict(tau_s=t, adev=float(np.sqrt(c[0] / c[2])), tdev_s=float(np.sqrt(c[1] / c[2])), terms=int(c[2]), runs=int(c[3]), bound=bool(c[2] < MIN_TERMS)) for t, c in sorted(acc.items())]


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
    phR = None
    try:
        f0, t, ph, step, R, phR = phase_series(z, fs, lvl)
        slope = float(np.polyfit(t, ph, 1)[0] / (2 * np.pi)); off = f0 + slope                                            # Hz, from the frequency given to the tool
        out.update(offset_hz=round(off, 4), offset_ppb=round(off / fc_car * 1e9, 3), unwrap_rate_hz=R, max_phase_step_rad=round(step, 3),
                   stability=stability(ph / (2 * np.pi * fc_car)))
    except ValueError as e:
        out.update(phase_error=str(e), stability=[])
        if "--skip-fades" in sys.argv:
            f0 = coarse_freq(z, fs); runs, v100, ph100, nflip = fade_runs(z, fs, f0); used = sum(b_ - a_ for a_, b_ in runs) / 100.0
            sl = [np.polyfit(np.arange(b_ - a_) / 100.0, ph100[a_:b_], 1)[0] / (2 * np.pi) for a_, b_ in runs]; wts = [b_ - a_ for a_, b_ in runs]
            off = f0 + float(np.average(sl, weights=wts)) if runs else None
            out["skip_fades"] = dict(POST_HOC="AMENDMENT 2, written after this track was seen; label any number from it as amended", flips=nflip, runs=len(runs),
                                     seconds_used=round(used, 1), fraction_used=round(used / (len(z) / fs), 4), offset_hz=(round(off, 4) if off is not None else None),
                                     offset_ppb=(round(off / fc_car * 1e9, 3) if off is not None else None),
                                     run_offsets_hz_min_max=[round(f0 + min(sl), 3), round(f0 + max(sl), 3)] if runs else None,
                                     stability=stability_runs(runs, ph100, 100.0, fc_car))
            if vor and runs:
                a_, b_ = max(runs, key=lambda r: r[1] - r[0]); seg = z[a_ * 40: b_ * 40]                # the longest run, scored as its own record
                f0r, _, _, _, Rr, phRr = phase_series(seg, fs, lvl); out["skip_fades"]["vor_longest_run"] = dict(seconds=(b_ - a_) / 100.0, **vor_checks(seg, fs, f0r, phRr, Rr))
    if vor and phR is not None:
        subs = {k: np.fromfile(f"{stem}_{k}_4k.c64", np.complex64)[n_out[0]:] for k in (name + "_subhi", name + "_sublo") if k in side["carriers_hz"]}
        out["vor"] = vor_checks(z, fs, f0, phR, R, subs or None)
    elif vor: out["vor"] = dict(not_scored="the phase could not be tracked, so no coherent amplitude exists")
    json.dump(out, open(f"{stem}_{name}_score.json", "w"), indent=1)
    print(f"{out['stem']} {name}: VALID {out['valid']} {checks}  level {out['level_db_1hz']} dB/1 Hz  ADC peak {pk:.4f}")
    if "offset_hz" in out: print(f"   offset {out['offset_hz']:+.3f} Hz ({out['offset_ppb']:+.2f} ppb) from {fc_car/1e6:.6f} MHz; unwrapped at {out['unwrap_rate_hz']:.0f} Hz, max step {out['max_phase_step_rad']} rad")
    else: print("   PHASE NOT SCORED:", out["phase_error"])
    if "skip_fades" in out:
        k_ = out["skip_fades"]; print(f"   SKIPPING FADES (post hoc): {k_['flips']} flips, {k_['runs']} runs >= 30 s, {k_['seconds_used']} s used ({k_['fraction_used']*100:.1f} %); offset {k_['offset_hz']} Hz ({k_['offset_ppb']} ppb), per-run {k_['run_offsets_hz_min_max']}")
        for r in k_["stability"]: print(f"      tau {r['tau_s']:>5} s  TDEV {r['tdev_s']*1e9:10.4f} ns  ADEV {r['adev']:.3e}  terms {r['terms']} in {r['runs']} runs{'  (BOUND)' if r['bound'] else ''}")
        if "vor_longest_run" in k_:
            v = k_["vor_longest_run"]; i_ = v["ident"]; print(f"      longest run {v['seconds']:.0f} s: 30 Hz AM {v['am_30hz_db']} dB; VOR-like {v['vor_like']} ({v['vor_like_basis']}); identifier identified {i_['identified']} " + (f"letters {i_.get('letters')!r} period {i_.get('period_s')} s marks {i_.get('contrast_sd')} sd fold {i_.get('fold_sd')} sd" if i_.get("found") else str(i_.get("reason"))))
    for r in out["stability"]: print(f"   tau {r['tau_s']:>5} s  TDEV {r['tdev_s']*1e9:10.4f} ns  ADEV {r['adev']:.3e}  terms {r['terms']}{'  (BOUND: < 10 terms)' if r['bound'] else ''}")
    if vor and "ident" in out["vor"]:
        v = out["vor"]; i_ = v["ident"]
        print(f"   VOR: 30 Hz AM {v['am_30hz_db']} dB; subcarrier {v['subcarrier_9960']}; VOR-like {v['vor_like']} ({v['vor_like_basis']})")
        print(f"   identifier: identified {i_['identified']}  " + (f"letters {i_.get('letters')!r} period {i_.get('period_s')} s mark height {i_.get('contrast_sd')} sd of the folded noise, fold {i_.get('fold_sd')} sd groups {i_.get('groups')}" if i_.get("found") else str(i_.get("reason"))))
    elif vor: print("   VOR:", out["vor"])
    return out


def selftest():
    rng = np.random.default_rng(5); fs = 4000.0; T = 400; n = int(fs * T); t = np.arange(n) / fs; fcar = 114.55e6
    # (a) white phase noise of known size on a carrier 3.21 Hz off: frequency recovered; TDEV(0.1 s) = the 10 Hz phase sd
    sd4k = 0.05; z = np.exp(1j * (2 * np.pi * 3.21 * t + sd4k * rng.standard_normal(n))).astype(np.complex64)
    f0, tt, ph, step, R, _ = phase_series(z, fs); off = f0 + np.polyfit(tt, ph, 1)[0] / (2 * np.pi); st = stability(ph / (2 * np.pi * fcar))
    want = sd4k / np.sqrt(400) / (2 * np.pi * fcar); t01 = [r for r in st if r["tau_s"] == 0.1][0]["tdev_s"]; t10 = [r for r in st if r["tau_s"] == 10][0]["tdev_s"]
    assert abs(off - 3.21) < 1e-4 and 0.85 < t01 / want < 1.15 and 0.07 < t10 / t01 < 0.14, (off, t01 / want, t10 / t01)   # white PM: TDEV falls as tau^-1/2
    assert [r for r in st if r["tau_s"] == 100][0]["bound"] is False and not any(r["tau_s"] == 300 for r in st)            # 400 s cannot give 300 s
    # (b) a random-walk-frequency clock must NOT average down
    fr = np.cumsum(rng.standard_normal(n)) * 2e-4; z = np.exp(1j * 2 * np.pi * np.cumsum(fr) / fs).astype(np.complex64)
    _, _, ph, _, _, _ = phase_series(z, fs); d = {r["tau_s"]: r["tdev_s"] for r in stability(ph / (2 * np.pi * fcar))}
    assert d[10] > 3 * d[0.1], d
    # (c) an unsafe unwrap is refused, not scored
    try: phase_series(np.exp(1j * 3.0 * rng.standard_normal(n)).astype(np.complex64), fs); ok = False
    except ValueError: ok = True
    assert ok, "noise was unwrapped and scored"
    # (c2) AMENDMENT 1: a +-2 rad, 0.51 Hz phase swing is refused at 10 Hz and tracked at 100 Hz; the swing is recovered
    sw = 2.0 * np.sin(2 * np.pi * 0.51 * t); z = (np.exp(1j * (2 * np.pi * 1.2 * t + sw)) + 0.5 * (rng.standard_normal(n) + 1j * rng.standard_normal(n))).astype(np.complex64)
    try: phase_series(z, fs, None); ok = False
    except ValueError: ok = True
    f0, tt, ph, step, R, phR = phase_series(z, fs, 39.0); res = ph - np.polyval(np.polyfit(tt, ph, 1), tt)
    assert ok and R == 100.0 and 1.2 < np.std(res) < 1.6, (ok, R, np.std(res))                                              # sd of a 2 rad sinusoid = 1.41
    # (d) a synthetic VOR at the shakedown's level (33.5 dB in 1 Hz), with the same phase swing, 30 Hz AM, and "DPA" keyed
    #     at 1020 Hz (10 % depth) every 8.2 s for 600 s: 30 Hz AM found, identifier decoded by folding
    T2 = 600; n2 = int(fs * T2); t2 = np.arange(n2) / fs; key = np.zeros(n2); unit = 0.1; code = {"D": "-..", "P": ".--.", "A": ".-"}; p0 = 0.7
    while p0 < T2 - 6:
        q = p0
        for ch in "DPA":
            for sy in code[ch]:
                L = unit * (3 if sy == "-" else 1); key[(t2 >= q) & (t2 < q + L)] = 1; q += L + unit
            q += 2 * unit
        p0 += 8.2
    amp = 1 + 0.3 * np.cos(2 * np.pi * 30 * t2) + 0.1 * key * np.cos(2 * np.pi * 1020 * t2); nz = 10 ** (-40.0 / 20) * np.sqrt(fs / 2)          # C/N0 40 dB-Hz: with the swing spreading the carrier, level_db_1hz reads ~33, as the shakedown did
    zv = (amp * np.exp(1j * (2 * np.pi * 0.9 * t2 + 2.0 * np.sin(2 * np.pi * 0.51 * t2))) + nz * (rng.standard_normal(n2) + 1j * rng.standard_normal(n2))).astype(np.complex64)
    lv = level_db_1hz(zv, fs); f0, tt, ph, step, R, phR = phase_series(zv, fs, lv); v = vor_checks(zv, fs, f0, phR, R)
    assert v["am_30hz_db"] >= 10 and v["vor_like"] and not v["subcarrier_9960"]["tested"] and v["ident"]["identified"] and v["ident"]["letters"] == "DPA", (lv, v)
    # (e) the same carrier with NO modulation: not VOR-like, no identifier
    z0 = (np.exp(1j * (2 * np.pi * 0.9 * t2 + 2.0 * np.sin(2 * np.pi * 0.51 * t2))) + nz * (rng.standard_normal(n2) + 1j * rng.standard_normal(n2))).astype(np.complex64)
    f0, tt, ph, step, R, phR = phase_series(z0, fs, level_db_1hz(z0, fs)); v0 = vor_checks(z0, fs, f0, phR, R)
    assert not v0["vor_like"] and not v0["ident"]["identified"], v0
    # (f) AMENDMENT 4: subcarrier tracks -- energy within +-600 Hz is present; plain noise is not
    sub_on = (0.15 * np.exp(1j * 16 * np.sin(2 * np.pi * 30 * t2[: int(fs * 120)])) + nz * (rng.standard_normal(int(fs * 120)) + 1j * rng.standard_normal(int(fs * 120)))).astype(np.complex64)
    sub_off = (nz * (rng.standard_normal(int(fs * 120)) + 1j * rng.standard_normal(int(fs * 120)))).astype(np.complex64)
    assert band_excess_db(sub_on, fs) >= 0.5 and abs(band_excess_db(sub_off, fs)) < 0.2, (band_excess_db(sub_on, fs), band_excess_db(sub_off, fs))
    # (g) AMENDMENT 2: white phase noise with three pi flips: the frozen rule refuses; skipping the fades gives the clean TDEV
    zc = np.exp(1j * (2 * np.pi * 0.7 * t + 0.05 * rng.standard_normal(n))).astype(np.complex64); zf = zc.copy()
    for tf_ in (90.0, 91.3, 250.0): zf[int(tf_ * fs):] *= -1
    try: phase_series(zf, fs, 40.0); ok = False
    except ValueError: ok = True
    runs, v100, ph100, nf = fade_runs(zf, fs, coarse_freq(zf, fs)); sr = {r["tau_s"]: r["tdev_s"] for r in stability_runs(runs, ph100, 100.0, fcar)}
    _, _, phc, _, _, _ = phase_series(zc, fs, 40.0); sc_ = {r["tau_s"]: r["tdev_s"] for r in stability(phc / (2 * np.pi * fcar))}
    assert ok and nf == 3 and len(runs) == 3 and all(0.8 < sr[k_] / sc_[k_] < 1.25 for k_ in (0.1, 1, 10)), (ok, nf, runs, sr, sc_)
    print(f"selftest: (a) offset {off:.5f} Hz (truth 3.21), TDEV(0.1 s)/expected {t01 / want:.3f}, TDEV(10)/TDEV(0.1) {t10 / t01:.3f}  (b) random-walk FM does not average down  "
          f"(c) noise refused  (c2) a 2 rad 0.51 Hz swing: refused at 10 Hz, tracked at 100 Hz  (d) synthetic VOR at {lv:.1f} dB: 30 Hz AM {v['am_30hz_db']} dB, "
          f"identifier {v['ident']['letters']} (period {v['ident']['period_s']} s, mark height {v['ident']['contrast_sd']} sd)  (e) bare carrier: {v0['ident'].get('reason', v0['ident'])}  (f) subcarrier excess on/off  (g) three pi flips: refused whole, scored in runs   PASS")


if __name__ == "__main__":
    if sys.argv[1] == "--selftest": selftest(); sys.exit(0)
    score(sys.argv[1], sys.argv[2], "--vor" in sys.argv)
