#!/usr/bin/env python3
"""bbgad@census -- a STATION CENSUS from bbgld's 'census*' captures (Survey, 2026-12-22): at this site, with this antenna, how many
FM stations carry RDS, how many FM stations carry HD Radio, how many TV channels carry ATSC 1.0 and how many carry ATSC 3.0.

Bob's four questions for the road (2026-12-22, via the lead), where TimeHat's job is surveys; stability is secondary.  This arm
COUNTS.  It times nothing, needs no watermark solution, and sends NOTHING to bbgld (the other arms' 'obs' would feed a second
receiver's marks into the host's KF), so a census can run beside any experiment on the same host.

Per capture it writes one record line to --out (default /var/lib/bbgld/census.jsonl, a few kB per capture, inside the SD budget):
  FM segment (87.5-108.5 MHz)  every US FM channel assigned to this tune (the tune whose centre is nearest, so each channel is
        judged once): its level (bbgad_rds.channel_levels: median bin within +-60 kHz over the band's median bin, at Welch 4096
        bins, i.e. 1465 Hz at 6 MS/s); an RDS decode (bbgad_rds.decode_rds) of the first RDS_S seconds of every channel at or over
        RDS_TRY_DB: RDS counts when at least 2 checkword-clean groups carry ONE PI (a random 104-bit match is ~1e-12 per
        position); the PI, the US call sign the PI encodes, the PS name where all four segments were seen.  HD: the HD arm's
        sideband screen (bbgad_hdradio.hd_stations, sidebands over the floor between channels), then a STOCK nrsc5 run on the
        channelized, comb-notched station: HD counts when nrsc5 synchronises and at least one PIDS block passes its CRC; the
        SIS name and facility id where decoded.
  TV segment (a US channel 2-36)  the channel is identified from the tune (bbgld's census items tune 0.4 MHz BELOW the channel
        centre, so the 8VSB pilot at the lower edge + 309.441 kHz sits inside the Mini's 86 % passband); the in-channel occupancy
        (median bin over c-2.4..c+2.0 MHz); the pilot (the largest bin within +-PILOT_WIN_HZ of nominal, over the median of
        its +-60 kHz neighbourhood, at PSD_NFFT bins, 22.9 Hz at 6 MS/s); the ATSC 3.0 bootstrap (atsc3_boot.find_bootstraps on the
        channel mixed to centre, its own threshold: 100 x the median normalised correlation, which noise reaches with
        probability ~e^-69 per sample).
        THE COMB.  The watermark is injected on this feed, and at VHF/UHF its lines stand 20-35 dB over the floor at these bins:
        an empty channel can show a "pilot".  A pilot candidate is therefore scored against the comb FAMILY at its own
        frequency modulo 32 kHz (the median, over every grid point in the passband, of the largest bin within +-1 bin over its
        +-8 kHz neighbourhood; a median, so the candidate itself cannot move it): it counts only when that family is weak
        (< COMB_FAMILY_DB) or the candidate stands PILOT_OVER_COMB_DB above it.  The record carries both numbers.
        Class: atsc3 (bootstraps), atsc1 (a pilot that is not the comb), occupied (occupancy over the quietest channel of the
        same band in the same capture by OCC_MIN_DB, neither), empty.  ATSC 1.0 decodability is stated separately: occupancy over
        that quietest channel >= 15 dB (A/53's threshold of visibility is ~15.2 dB SNR); the quietest channel may itself hold a
        weak station, so that SNR is a LOWER bound.
  Every segment carries its ADC peak, rms and clip fraction from the sidecar, and its gains.

RAM (the lead, MEASURED on TimeHat 2026-12-22: /dev/shm 4.0 GB, bbgld's RAM spool cap 3072 MB, a cold-start raw 0.91 GB, TTL 280 s):
  * TV captures are read in place, inside bbgld's TTL (they take seconds), on their own thread; never linked.
  * an FM capture takes minutes, so it is HARDLINKED into --work (same tmpfs) and decoded segment by segment, each segment's
    bytes PUNCHED OUT of the file (fallocate PUNCH_HOLE | KEEP_SIZE) as soon as it is done, so the held raw shrinks as it goes.
    At most ONE census raw is held across all items, and none is linked while /dev/shm has under SHM_MIN_FREE_GB free; a
    skip is logged and recorded.  A raw outside the RAM spool (a kept raw on the card) is read in place and never punched.
  * a MemAvailable gate before every heavy step (the arms' rule), recorded.

    bbgad_census.py --sock /run/bbgld/bbgad.sock --out /var/lib/bbgld/census.jsonl [--items census] [--work /dev/shm/bbgad-census]
    bbgad_census.py --summary /var/lib/bbgld/census.jsonl [--round-s 1800] [--round-offset-s 1500]   # the four counts per round, and over the night
    bbgad_census.py --file CAPTURE.cs16 [--meta SIDECAR] [--out F]              # one capture by hand (a diagnosis, not the census)
    bbgad_census.py --selftest                                                  # synthetic; touches no radio and no bbgld
"""
import argparse, collections, ctypes, json, os, queue, shutil, socket, sys, tempfile, threading, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "hdfold")):
    if p not in sys.path: sys.path.append(p)
import wms as _wms

VERSION = "2026-12-22-census4"   # census4: the receiver-offset memory is seeded at start from the arm's own records (bbgld restarts the arm every series cycle)
# census3: an off-trend pilot on an OCCUPIED channel counts as ATSC 1.0, flagged (a precise carrier offset; the lead)
# census2: pilots judged against the receiver's own frequency offset; comb family at 32 AND 64 kHz; RDS counted by PI
ARM_NAME = "census"
RDS_S = float(os.environ.get("CENSUS_RDS_S", "4.0"))          # seconds of each FM channel given to the RDS decode
RDS_TRY_DB = float(os.environ.get("CENSUS_RDS_TRY_DB", "6.0"))   # channel level at or over which an RDS decode is tried
FM_LEVEL_DB = 15.0                                               # "an FM station" for the count (bbgad_rds.MIN_LEVEL_DB)
HD_SCREEN_DB = 1.0                                               # bbgad_hdradio.hd_stations' default screen
FM_BUDGET_S = float(os.environ.get("CENSUS_FM_BUDGET_S", "420"))  # wall time for one FM capture; past it, decodes are skipped (recorded)
FM_ASSIGN_HZ = 2.05e6                                            # a channel belongs to a tune within this of its centre
PSD_NFFT = 1 << 18                                               # TV bins: 22.9 Hz at 6 MS/s
PILOT_OFF_HZ = 309_440.559                                       # 8VSB pilot above the lower channel edge (A/53: 0.309440559 MHz)
PILOT_WIN_HZ = 20e3                                              # covers the FCC precise offsets (+-10.762 kHz and the like)
PILOT_MIN_DB = 20.0                                              # over its +-60 kHz median: the max of ~1750 noise bins is ~+10 dB there
COMB_HZ = 32000.0
COMB_FAMILY_DB = 8.0                                             # a family this far over its local floor is a comb family
PILOT_OVER_COMB_DB = 10.0
OCC_MIN_DB = 6.0
DECODABLE_DB = 15.0
TUNE_BELOW_HZ = 0.4e6
# census2 (2026-12-22, from the first round on TimeHat): a genuine 8VSB pilot sits at its nominal frequency times (1 + the RECEIVER's
# frequency error), the same few ppm for every station (MEASURED: +4.1 to +4.3 ppm on 14 UHF pilots, one Mini), while the comb's
# lines and spurs do not.  The first round counted 7 ATSC 1.0 on VHF where the lines sat 5-15 kHz off that trend (ch2-5, 9, 13).
PRED_TOL_HZ = 1200.0                                             # a pilot within this of its predicted frequency (covers +-1 ppm of station error at 600 MHz)
PILOT_PRED_MIN_DB = 12.0                                         # over its +-60 kHz median, searched over +-PRED_TOL_HZ only (~105 bins: a noise max is ~+8 dB)
EPS_STRONG_DB, EPS_AGREE_PPM, EPS_MIN_N = 25.0, 0.5, 2           # the receiver's offset from >= 2 strong, non-comb pilots agreeing within 0.5 ppm
EPS_STATE = collections.defaultdict(lambda: collections.deque(maxlen=20))   # device -> recent offsets (ppm) from earlier captures                                            # the census items tune this far below the channel centre
SHM_MIN_FREE_GB = float(os.environ.get("CENSUS_SHM_MIN_FREE_GB", "1.5"))
MEM_FLOOR_GB = float(os.environ.get("CENSUS_MEM_FLOOR_GB", "1.5"))
TV_NEED_GB, FM_NEED_GB = 0.8, 0.6                                # this arm's own peak per TV channel / per FM station (estimates; the run records MemAvailable)


# ------------------------------------------------------------------------------------------------------ small helpers
def tv_channel_center(fc_hz):
    """-> (channel, centre Hz) for a census tune (0.4 MHz below a centre, or on it), or None.  US channels after the repack:
    2-4 (54-72), 5-6 (76-88), 7-13 (174-216), 14-36 (470-608)."""
    f = fc_hz + TUNE_BELOW_HZ
    cands = [(ch, 57e6 + 6e6 * (ch - 2)) for ch in (2, 3, 4)] + [(5, 79e6), (6, 85e6)] + \
            [(ch, 177e6 + 6e6 * (ch - 7)) for ch in range(7, 14)] + [(ch, 473e6 + 6e6 * (ch - 14)) for ch in range(14, 37)]
    best = min(cands, key=lambda t: abs(t[1] - f))
    return best if abs(best[1] - f) <= 0.45e6 else None


def tv_band(ch):
    return "vhf-lo" if ch <= 6 else ("vhf-hi" if ch <= 13 else "uhf")


def pi_to_call(pi):
    """US RBDS: the call sign a PI code encodes (K 0x1000-0x54A7, W 0x54A8-0x994F), or None outside those ranges."""
    for base, top, first in ((4096, 21671, "K"), (21672, 39247, "W")):
        if base <= pi <= top:
            n = pi - base; return first + chr(65 + n // 676) + chr(65 + (n % 676) // 26) + chr(65 + n % 26)
    return None


def call_to_pi(call):
    first = {"K": 4096, "W": 21672}[call[0]]; a, b, c = (ord(x) - 65 for x in call[1:4])
    return first + 676 * a + 26 * b + c


def rds_summary(groups):
    """decode_rds groups [(start_bit, [A, B, C, D])] -> dict: n_groups, the PI with the most groups and its count, the call sign,
    the PS name (0A/0B segments; None until all four were seen; a segment's characters by majority)."""
    pis = collections.Counter(blk[0] for _, blk in groups)
    if not pis: return {"n_groups": 0, "pi": None, "pi_groups": 0, "call": None, "ps": None, "rds": False}
    pi, n = pis.most_common(1)[0]; segs = collections.defaultdict(collections.Counter)
    for _, blk in groups:
        if blk[0] != pi or (blk[1] >> 12) != 0: continue
        segs[blk[1] & 3][blk[3]] += 1
    ps = None
    if len(segs) == 4:
        chars = []
        for s in range(4):
            w = segs[s].most_common(1)[0][0]; chars += [chr(w >> 8) if 32 <= (w >> 8) < 127 else "?", chr(w & 255) if 32 <= (w & 255) < 127 else "?"]
        ps = "".join(chars)
    return {"n_groups": int(sum(pis.values())), "pi": f"{pi:04X}", "pi_groups": int(n), "call": pi_to_call(pi), "ps": ps, "rds": bool(n >= 2),
            "other_pis": {f"{k:04X}": int(v) for k, v in pis.items() if k != pi}}


def mem_available_gb():
    try:
        for l in open("/proc/meminfo"):
            if l.startswith("MemAvailable:"): return int(l.split()[1]) / 1048576.0
    except OSError: pass
    return None


def mem_ok(need_gb):
    a = mem_available_gb(); return (a is None or a - need_gb >= MEM_FLOOR_GB), (None if a is None else round(a, 2))


def shm_free_gb(path="/dev/shm"):
    try: return shutil.disk_usage(path).free / 1e9
    except OSError: return None


_OUT_LOCK = threading.Lock()
def append_record(out_path, obj):
    """One record -> ONE write(2) on an O_APPEND fd, under a lock (the lead, 2026-12-22): the FM and TV workers both append,
    and a buffered text write of a record over the 8 KB buffer is several syscalls that can interleave between threads."""
    line = (json.dumps(obj, default=str) + "\n").encode()
    with _OUT_LOCK:
        fd = os.open(out_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            v = memoryview(line)
            while v: v = v[os.write(fd, v):]
        finally: os.close(fd)


_libc = None
def punch(path, upto_bytes):
    """Free a tmpfs file's pages below upto_bytes (fallocate PUNCH_HOLE | KEEP_SIZE): reads there return zeros afterwards, the
    size is unchanged.  -> True on success.  Only ever called on this arm's own hardlink of a RAM-spool raw."""
    global _libc
    try:
        if _libc is None:
            _libc = ctypes.CDLL(None, use_errno=True); _libc.fallocate.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_long, ctypes.c_long]
        fd = os.open(path, os.O_RDWR)
        try: return _libc.fallocate(fd, 3, 0, int(upto_bytes)) == 0
        finally: os.close(fd)
    except Exception:
        return False


def seg_levels(side, i):
    for lv in side.get("levels") or []:
        if lv.get("i") == i: return {k: lv.get(k) for k in ("peak", "rms", "clip_frac")}
    return None


# ------------------------------------------------------------------------------------------------------ TV
def welch_psd(x, nfft=PSD_NFFT):
    """Hann-windowed periodogram average at 50 % overlap, fftshifted, in linear power per bin (relative)."""
    w = np.hanning(nfft).astype(np.float32); acc = np.zeros(nfft, np.float64); n = 0
    for s in range(0, len(x) - nfft + 1, nfft // 2):
        acc += np.abs(np.fft.fft(x[s:s + nfft] * w)) ** 2; n += 1
    return np.fft.fftshift(acc / max(n, 1))


def comb_family_db(P, f_rf, f0, bw, exclude=(None, 0.0), passband=None, spacing=COMB_HZ):
    """(Spacing: 32 kHz is the PEROUT grid; at low harmonic numbers the evens are weak and the line spacing is 64 kHz, so a
    32 kHz median over alternating full and empty points under-reads a comb there: callers take the larger of the two.)
    The comb family through frequency f0 (absolute RF): the median over grid points f0 + k*32 kHz inside the passband of
    (largest bin within +-1 bin) over (median of +-8 kHz), in dB; a grid point within exclude[1] of exclude[0] is left out."""
    lo, hi = passband; vals = []; nb8 = int(8000 / bw)
    k0 = int(np.ceil((lo - f0) / spacing)); k1 = int(np.floor((hi - f0) / spacing))
    for k in range(k0, k1 + 1):
        fk = f0 + k * spacing
        if exclude[0] is not None and abs(fk - exclude[0]) < exclude[1]: continue
        i = int(round((fk - f_rf[0]) / bw))
        if i - nb8 < 0 or i + nb8 >= len(P): continue
        loc = np.median(P[i - nb8:i + nb8 + 1]); vals.append(10 * np.log10(P[i - 1:i + 2].max() / max(loc, 1e-30)))
    return (round(float(np.median(vals)), 1) if vals else None), len(vals)


def families(P, f, f_pk, bw, pb):
    """-> (the larger comb family through f_pk, its point count, the 32 kHz figure, the 64 kHz figure)."""
    a, na = comb_family_db(P, f, f_pk, bw, exclude=(f_pk, 2 * bw), passband=pb, spacing=COMB_HZ)
    b, nb_ = comb_family_db(P, f, f_pk, bw, exclude=(f_pk, 2 * bw), passband=pb, spacing=2 * COMB_HZ)
    best = max([v for v in (a, b) if v is not None], default=None)
    return best, (na if best == a else nb_), a, b


def judge_pilots(segs, eps_hint_ppm=None):
    """Judge every TV segment's pilot against the receiver's frequency offset: estimated from this capture's strong non-comb
    pilots (>= EPS_MIN_N agreeing within EPS_AGREE_PPM), else eps_hint_ppm (earlier captures on this receiver), else none.  With an
    offset, the pilot is searched again within +-PRED_TOL_HZ of its predicted frequency (from the kept PSD when present, else
    from the recorded wide-window peak) and counts only when it stands PILOT_PRED_MIN_DB there and is not a comb line; a wide-window
    line that fails this is recorded as off_trend_line.  Without one, the wide rule stands and the pilot is marked unverified.
    -> (eps_ppm or None, source).  Removes the private '_psd'."""
    r = [s["pilot"]["f_off_hz"] / (s["centre_hz"] - 3e6 + PILOT_OFF_HZ) * 1e6 for s in segs
         if (s.get("pilot") or {}).get("db") is not None and s["pilot"]["db"] >= EPS_STRONG_DB and not s["pilot"].get("is_comb")]
    eps, src = None, "none"
    if r:
        med = float(np.median(r)); agree = [v for v in r if abs(v - med) <= EPS_AGREE_PPM]
        if len(agree) >= EPS_MIN_N: eps, src = float(np.median(agree)), f"this capture ({len(agree)} of {len(r)} strong pilots)"
    if eps is None and eps_hint_ppm is not None: eps, src = float(eps_hint_ppm), "earlier captures on this receiver"
    for s in segs:
        pl = s.get("pilot"); psd = s.pop("_psd", None)
        if not pl or pl.get("db") is None: continue
        fp = s["centre_hz"] - 3e6 + PILOT_OFF_HZ
        if eps is None:
            pl.update(rule="wide (no receiver offset known)", unverified=bool(pl.get("found"))); continue
        f_pred = fp * (1 + eps * 1e-6); pl["eps_ppm"] = round(eps, 3); pl["eps_source"] = src; pl["rule"] = f"within {PRED_TOL_HZ:.0f} Hz of the predicted pilot"
        if psd is not None:
            P, f0, bw, pb, _ = psd; f = f0 + np.arange(P.size) * bw
            w = np.abs(f - f_pred) <= PRED_TOL_HZ; nb = np.abs(f - fp) <= 60e3
            i = int(np.flatnonzero(w)[np.argmax(P[w])]); f_pk = float(f[i]); pdb = float(10 * np.log10(P[i] / max(np.median(P[nb]), 1e-30)))
            fam, _, fam32, fam64 = families(P.astype(np.float64), f, f_pk, bw, pb)
            is_comb = fam is not None and fam >= COMB_FAMILY_DB and pdb - fam < PILOT_OVER_COMB_DB
            pl["pred"] = {"db": round(pdb, 1), "res_hz": round(f_pk - f_pred, 1), "comb_family_db": fam, "is_comb": bool(is_comb)}
        else:                                                    # a census1 record: only its wide-window peak was kept
            res = pl["f_off_hz"] - (f_pred - fp); pdb = pl["db"]; is_comb = bool(pl.get("is_comb"))
            ok_pos = abs(res) <= PRED_TOL_HZ
            pl["pred"] = {"db": pdb if ok_pos else None, "res_hz": round(res, 1), "comb_family_db": pl.get("comb_family_db"), "is_comb": is_comb, "from": "wide peak (no stored spectrum)"}
            pdb = pdb if ok_pos else -99.0
        wide = bool(pl.get("found")); pl["found"] = bool(pdb >= PILOT_PRED_MIN_DB and not is_comb)
        pl["off_trend_line"] = bool(wide and not pl["found"])
    return eps, src


def analyse_tv(x, fs, fc):
    """One TV segment's IQ -> dict (channel, occupancy, pilot, comb family at the pilot, bootstraps, class before the band floor)."""
    import atsc3_boot as B
    from bbgad_atsc3 import to_bs_rate
    cc = tv_channel_center(fc)
    if cc is None: return {"fc_hz": fc, "skipped": "not a census TV tune"}
    ch, c = cc; out = {"ch": ch, "band": tv_band(ch), "fc_hz": fc, "centre_hz": c}
    P = welch_psd(x); bw = fs / PSD_NFFT; f = (np.arange(PSD_NFFT) - PSD_NFFT // 2) * bw + fc
    pb = (fc - 0.43 * fs, fc + 0.43 * fs)
    occ_m = (f >= max(c - 2.4e6, pb[0])) & (f <= min(c + 2.0e6, pb[1]))
    out["occ_db"] = round(float(10 * np.log10(np.median(P[occ_m]) + 1e-30)), 2)
    fp = c - 3e6 + PILOT_OFF_HZ; out["rbw_hz"] = round(bw, 2)
    if pb[0] + 70e3 <= fp <= pb[1] - 70e3:
        w = np.abs(f - fp) <= PILOT_WIN_HZ; nb = np.abs(f - fp) <= 60e3
        i = int(np.flatnonzero(w)[np.argmax(P[w])]); f_pk = float(f[i])
        pdb = 10 * np.log10(P[i] / max(np.median(P[nb]), 1e-30))
        fam, nfam, fam32, fam64 = families(P, f, f_pk, bw, pb)
        is_comb = fam is not None and fam >= COMB_FAMILY_DB and pdb - fam < PILOT_OVER_COMB_DB
        out["pilot"] = {"db": round(float(pdb), 1), "f_off_hz": round(f_pk - fp, 1), "win_hz": PILOT_WIN_HZ, "comb_family_db": fam, "comb_family_32k_db": fam32,
                        "comb_family_64k_db": fam64, "comb_points": nfam, "is_comb": bool(is_comb), "found": bool(pdb >= PILOT_MIN_DB and not is_comb)}
        out["_psd"] = (P.astype(np.float32), float(f[0]), bw, pb, fp)
    else:
        out["pilot"] = {"found": False, "why": "pilot outside the passband at this tune"}
    ok, avail = mem_ok(TV_NEED_GB); out["mem_gb"] = avail
    if ok:
        k = np.arange(len(x), dtype=np.float64)
        xc = (x * np.exp(-2j * np.pi * (c - fc) * k / fs)).astype(np.complex64); del k
        marks = B.find_bootstraps(to_bs_rate(xc, fs), thr=100); del xc
        out["bootstraps"] = len(marks); out["bootstrap_q"] = [round(q, 1) for _, q in marks[:8]]
        if len(marks) >= 2:
            d = np.diff([p for p, _ in marks]) / B.FS_BS * 1e3; out["bootstrap_spacing_ms"] = [round(float(v), 3) for v in d[:6]]
    else:
        out["bootstraps"] = None; out["bootstrap_skipped"] = "memory"
    return out


def classify_tv(segs):
    """Add 'floor_db' (the quietest channel of the same band in this capture), 'occ_over_floor_db' and 'class' to each TV result."""
    floors = {}
    for s in segs:
        if "occ_db" in s: floors[s["band"]] = min(floors.get(s["band"], 1e9), s["occ_db"])
    for s in segs:
        if "occ_db" not in s: continue
        s["floor_db"] = round(floors[s["band"]], 2); s["occ_over_floor_db"] = round(s["occ_db"] - floors[s["band"]], 2)
        pl = s.get("pilot") or {}; s.pop("atsc1_basis", None)
        if s.get("bootstraps"): s["class"] = "atsc3"
        elif pl.get("found"): s["class"] = "atsc1"; s["atsc1_basis"] = "pilot on the receiver's trend" if pl.get("eps_ppm") is not None else "pilot, receiver offset unknown"
        elif pl.get("off_trend_line") and not pl.get("is_comb") and s["occ_over_floor_db"] >= OCC_MIN_DB:
            # the lead (2026-12-22): a station on an FCC precise carrier offset puts its pilot kHz off nominal, so off the trend; what
            # separates it from a spur or comb line is a channel that is OCCUPIED.  Counted, and flagged with its offset from the trend
            s["class"] = "atsc1"; s["atsc1_basis"] = f"off-trend pilot on an occupied channel ({(pl.get('pred') or {}).get('res_hz')} Hz from the trend at the prediction; wide peak {pl.get('f_off_hz')} Hz from nominal): a precise offset?"
        elif s["occ_over_floor_db"] >= OCC_MIN_DB: s["class"] = "occupied"
        else: s["class"] = "empty"
        s["decodable_level"] = bool(s["class"] in ("atsc1", "atsc3") and s["occ_over_floor_db"] >= DECODABLE_DB)
    return segs


# ------------------------------------------------------------------------------------------------------ FM
def analyse_fm(mm, a, b, fs, fc, workdir, deadline, log=print):
    """One FM segment (input samples [a, b)) -> dict: every assigned channel's level, RDS and HD result."""
    import bbgad_rds as R, bbgad_hdradio as H
    look = _wms.iq(mm, a, min(b, a + (1 << 20)))
    chans = [ch for ch in np.arange(88.1e6, 107.95e6, 0.2e6) if abs(ch - fc) <= FM_ASSIGN_HZ]
    levels = dict(R.channel_levels(look, fs, fc, chans=chans))
    hd = dict((st, d) for st, d in H.hd_stations(look, fs, fc, min_db=-99.0) if abs(st - fc) <= FM_ASSIGN_HZ)
    loc = H.locate_comb(look, fs); notch = loc["contrast_db"] >= H.NOTCH_MIN_DB and loc["second_phase_margin_db"] >= H.NOTCH_MIN_DB
    del look
    D = R.decim_for(fs); nr = min(b - a, int(RDS_S * fs)); out = {"fc_hz": fc, "notch": {"applied": bool(notch), "contrast_db": loc["contrast_db"]}, "stations": []}
    for ch in sorted(levels, key=lambda c: -levels[c]):
        st = {"f_hz": int(round(ch)), "level_db": levels[ch], "hd_screen_db": hd.get(int(round(ch)))}
        if levels[ch] >= RDS_TRY_DB:
            if time.monotonic() > deadline: st["rds_skipped"] = "budget"
            elif not mem_ok(FM_NEED_GB)[0]: st["rds_skipped"] = "memory"
            else:
                y = R.mix_decimate(lambda lo, hi: _wms.iq(mm, a + lo, a + hi), nr, ch - fc, fs, D)
                st.update(rds_summary(R.decode_rds(y, fs / D)["groups"])); del y
        if st["hd_screen_db"] is not None and st["hd_screen_db"] >= HD_SCREEN_DB:
            if time.monotonic() > deadline: st["hd_skipped"] = "budget"
            elif not mem_ok(FM_NEED_GB)[0]: st["hd_skipped"] = "memory"
            else:
                try:
                    y = H.channelize_stream(mm, a, b, fs, fc, ch)
                    if notch: y, _ = H.notch_comb(y, float(H.FS), (loc["line_phase_hz"] - (ch - fc)) % H.COMB_HZ)
                    sync, blocks, pids, sis = H.nrsc5_run(y, workdir, f"census{int(ch) // 1000}"); del y
                    ok = [p for p in pids if p["ok"]]
                    st["hd"] = {"sync": bool(sync), "n_blocks": len(blocks), "n_pids_ok": len(ok), "n_pids": len(pids),
                                "lock_frac": (round(float(np.mean([p["b65"] for p in ok])), 3) if ok else None), "sis_name": sis.get("name"), "fac": sis.get("fac"),
                                "decoded": bool(sync and ok)}
                except Exception as e:                       # nrsc5 missing or failing is an HD fault, never "the raw expired"
                    st["hd"] = {"decoded": False, "error": f"{type(e).__name__}: {e}"}
        out["stations"].append(st)
    return out


# ------------------------------------------------------------------------------------------------------ a capture
def process(iq_path, meta_path, out_path, workdir, held=False, log=print):
    """One census capture -> the record written to out_path (and returned).  held: iq_path is this arm's own hardlink in the RAM
    spool, so each segment's bytes may be punched out once done."""
    t0 = time.monotonic(); mm, side = _wms.load_capture(iq_path, meta_path); fs = float(side["rate_hz"])
    bps = 2 * np.dtype(mm.dtype).itemsize
    rec = {"arm": ARM_NAME, "version": VERSION, "capture_id": side.get("capture_id"), "item": side.get("item"), "iq_name": side.get("iq_name") or os.path.basename(iq_path),
           "device": side.get("device"), "rate_hz": fs, "t_session_start": side.get("t_session_start"), "host": side.get("host"),
           "site_const_version": os.environ.get("SITE_CONST_VERSION"), "antenna": os.environ.get("CENSUS_ANTENNA"),
           "transport": (side.get("transport") or {}).get("verdict"), "held": held, "segments": []}
    deadline = t0 + FM_BUDGET_S; tv = []
    for seg in side["segments"]:
        fc = float(seg["fc_hz"]); a = int(seg["start"]) + int(_wms.SETTLE_S * fs); b = int(seg["end"])
        gains = {k: seg.get(k) for k in ("lna", "mixer", "vga")}; lv = seg_levels(side, seg.get("i"))
        if 87.5e6 <= fc <= 108.5e6:
            r = analyse_fm(mm, a, b, fs, fc, workdir, deadline, log=log); r["kind"] = "fm"
        elif tv_channel_center(fc):
            ok, g = mem_ok(TV_NEED_GB)
            if b - a < 2 * PSD_NFFT:
                r = {"fc_hz": fc, "skipped": f"segment too short ({b - a} samples after the settle)"}
            elif ok:
                x = _wms.iq(mm, a, b); r = analyse_tv(x, fs, fc); del x
            else:
                r = {"fc_hz": fc, "skipped": "memory", "mem_gb": g}
            r["kind"] = "tv"; tv.append(r)
        else:
            r = {"fc_hz": fc, "kind": "other", "skipped": "not a census tune"}
        r.update(i=seg.get("i"), role=seg.get("role"), gains=gains, adc=lv); rec["segments"].append(r)
        if held:   # the hold is a hardlink: punch only once ours is the LAST name, so no other reader of the inode sees zeros
            try: nl = os.stat(iq_path).st_nlink
            except OSError: nl = None
            r["punched"] = punch(iq_path, b * bps) if nl == 1 else f"deferred (st_nlink {nl}: the spool name still exists)"
    dev = side.get("device") or "?"; st_ = EPS_STATE[dev]
    eps, src = judge_pilots(tv, float(np.median(st_)) if st_ else None)
    if eps is not None and src.startswith("this capture"): st_.append(eps)
    rec["receiver_offset_ppm"] = None if eps is None else round(eps, 3); rec["receiver_offset_source"] = src
    classify_tv(tv)
    dedupe_rds(rec)
    rec["elapsed_s"] = round(time.monotonic() - t0, 1); rec["t_done"] = time.time()
    rec["counts"] = counts_of([rec])
    if out_path:
        append_record(out_path, rec)
    c = rec["counts"]
    log(f"{rec['iq_name']}: {rec['elapsed_s']} s; FM {c['fm_stations']} stations >= {FM_LEVEL_DB:.0f} dB, RDS {c['rds']} PIs on {c['rds_freqs']} freqs, HD {c['hd_decoded']} decoded "
        f"of {c['hd_screened']} screened; TV ATSC 1.0 {c['atsc1']} ({c['atsc1_decodable']} at a decodable level), ATSC 3.0 {c['atsc3']}, "
        f"occupied-unclassified {c['occupied']}, pilot-like lines off the receiver's trend {c['pilot_lines_off_trend']}, of {c['tv_channels']} channels; "
        f"receiver offset {rec['receiver_offset_ppm']} ppm ({rec['receiver_offset_source']})")
    return rec


def dedupe_rds(rec):
    """A PI decoded on several frequencies (an image or intermodulation copy of a strong local station; MEASURED in the first round:
    WDCB's PI at 88.1, 90.9 and 91.7 MHz with the 90 MHz tune at -10 dBFS rms) is that station once, at its strongest frequency;
    the others are marked pi_copy_of.  A genuine translator carrying the same PI is undercounted by this, and stays visible in the record."""
    best = {}
    for s in rec["segments"]:
        for st in s.get("stations", []) if s.get("kind") == "fm" else []:
            if st.get("rds") and (st["pi"] not in best or st["level_db"] > best[st["pi"]]["level_db"]): best[st["pi"]] = st
    for s in rec["segments"]:
        for st in s.get("stations", []) if s.get("kind") == "fm" else []:
            if st.get("rds") and best[st["pi"]] is not st: st["pi_copy_of"] = best[st["pi"]]["f_hz"]


def counts_of(recs):
    """The four counts (and context) over the segments of the given records, each station or channel counted once (by frequency):
    a station counts if ANY of the records found it."""
    fm, rds, hds, hdd, a1, a1d, a3, occ, tvc, rdsf, offt, a1o = set(), set(), set(), set(), set(), set(), set(), set(), set(), set(), set(), set()
    for r in recs:
        for s in r["segments"]:
            if s.get("kind") == "fm":
                for st in s.get("stations", []):
                    if st["level_db"] >= FM_LEVEL_DB: fm.add(st["f_hz"])
                    if st.get("rds"): rds.add(st["pi"]); rdsf.add(st["f_hz"])
                    if (st.get("hd_screen_db") or -99) >= HD_SCREEN_DB: hds.add(st["f_hz"])
                    if (st.get("hd") or {}).get("decoded"): hdd.add(st["f_hz"])
            elif s.get("kind") == "tv" and "class" in s:
                tvc.add(s["ch"]); {"atsc1": a1, "atsc3": a3, "occupied": occ}.get(s["class"], set()).add(s["ch"])
                if s["class"] == "atsc1" and s.get("decodable_level"): a1d.add(s["ch"])
                if (s.get("pilot") or {}).get("off_trend_line"): offt.add(s["ch"])
                if s["class"] == "atsc1" and str(s.get("atsc1_basis", "")).startswith("off-trend"): a1o.add(s["ch"])
    return {"fm_stations": len(fm), "rds": len(rds), "hd_screened": len(hds), "hd_decoded": len(hdd), "atsc1": len(a1), "atsc1_decodable": len(a1d),
            "atsc3": len(a3), "occupied": len(occ), "tv_channels": len(tvc), "rds_freqs": len(rdsf), "pilot_lines_off_trend": len(offt), "atsc1_off_trend": len(a1o)}


def rejudge_census1(recs):
    """census1 records (before the receiver-offset judge): judge their pilots from the recorded wide-window peaks with ONE receiver
    offset per receiver, estimated from that receiver's strong pilots in the given records, then re-classify, de-duplicate RDS by
    PI and recount, in place."""
    old = [r for r in recs if "segments" in r and "receiver_offset_source" not in r]
    for dev in sorted({r.get("device") or "?" for r in old}):
        mine = [r for r in old if (r.get("device") or "?") == dev]
        tv = [s for r in mine for s in r["segments"] if s.get("kind") == "tv" and "pilot" in s]
        eps, src = judge_pilots(tv)
        for r in mine:
            r["receiver_offset_ppm"] = None if eps is None else round(eps, 3); r["receiver_offset_source"] = f"{src}; rejudged from a census1 record"
            classify_tv([s for s in r["segments"] if s.get("kind") == "tv"]); dedupe_rds(r); r["counts"] = counts_of([r])


def rejudge_round(recs):
    """Records judged with NO receiver offset (the first VHF capture after an arm restart) re-judged from their wide-window
    peaks with the median offset of the SAME receiver's other records in the round, in place."""
    e_r = collections.defaultdict(list)                 # per RECEIVER: an offset belongs to one crystal (the lead's review)
    for r in recs:
        if r.get("receiver_offset_ppm") is not None: e_r[r.get("device") or "?"].append(r["receiver_offset_ppm"])
    for r in recs:                                  # judged with no offset (first VHF after an arm restart): use the round's
        if r.get("receiver_offset_ppm") is None and e_r.get(r.get("device") or "?"):
            tvs = [s for s in r["segments"] if s.get("kind") == "tv" and "pilot" in s]
            for s in tvs:
                if s["pilot"].get("unverified") is not None: s["pilot"]["found"] = bool(s["pilot"].pop("unverified")) or bool(s["pilot"].get("found"))
            eps, src = judge_pilots(tvs, float(np.median(e_r[r.get("device") or "?"])))
            r["receiver_offset_ppm"] = None if eps is None else round(eps, 3); r["receiver_offset_source"] = f"{src}; the round's, at summary"


def summary(path, round_s=1800.0, round_offset_s=1500.0):
    """Per round (the iq_name's grid slot, floored to round_s after subtracting round_offset_s, so that one round is the FM item at
    +1560 s and the TV items at +300/600/900 s of the NEXT half hour, :26 to :45 and :56 to :15): the four counts from that round's captures; then per station, the
    number of captures that counted it over the number that tuned it."""
    import calendar
    allr = [json.loads(l) for l in open(path) if l.strip()]
    recs = [r for r in allr if "segments" in r]; skips = [r for r in allr if "segments" not in r]
    def slot(r):
        s = (r.get("iq_name") or "")[:15]
        try: t = calendar.timegm(time.strptime(s, "%Y%m%dT%H%M%S"))
        except ValueError: t = r.get("t_done") or r.get("t") or 0
        return int((t - round_offset_s) // round_s * round_s + round_offset_s)
    rounds = collections.defaultdict(list)
    for r in recs: rounds[slot(r)].append(r)
    for t in rounds:
        rejudge_census1(rounds[t])
        rejudge_round(rounds[t])
        for r in rounds[t]:                                  # classification is a pure function of the stored fields: apply today's rule to every record
            classify_tv([s for s in r["segments"] if s.get("kind") == "tv" and "occ_db" in s]); dedupe_rds(r); r["counts"] = counts_of([r])
    print(f"{'round (Z)':<17} {'RDS':>4} {'HD':>4} {'A1':>4} {'A3':>4} | {'FM>=15':>6} {'RDSfq':>5} {'HDscr':>5} {'A1dec':>5} {'offtr':>5} {'occ':>4} {'TVch':>4}  ppm  items")
    seen = collections.defaultdict(collections.Counter); tuned = collections.defaultdict(collections.Counter); hd_names = collections.defaultdict(set)
    for t in sorted(rounds):
        c = counts_of(rounds[t]); items = sorted({r.get("item") for r in rounds[t]})
        ppm = sorted({r.get("receiver_offset_ppm") for r in rounds[t] if r.get("receiver_offset_ppm") is not None})
        print(f"{time.strftime('%Y-%m-%d %H:%M', time.gmtime(t)):<17} {c['rds']:>4} {c['hd_decoded']:>4} {c['atsc1']:>4} {c['atsc3']:>4} | {c['fm_stations']:>6} "
              f"{c['rds_freqs']:>5} {c['hd_screened']:>5} {c['atsc1_decodable']:>5} {c['pilot_lines_off_trend']:>5} {c['occupied']:>4} {c['tv_channels']:>4}  "
              f"{','.join(f'{v:+.2f}' for v in ppm) or '-'}  {','.join(items)}")
        for r in rounds[t]:
            for s in r["segments"]:
                if s.get("kind") == "fm":
                    tuned["fm"]["all"] += 1
                    for st in s.get("stations", []):
                        if st.get("rds") and not st.get("pi_copy_of"): seen["rds"][f"{st.get('call') or st.get('pi')} {st['f_hz'] / 1e6:.1f}"] += 1
                        if (st.get("hd") or {}).get("decoded"):          # one station per FREQUENCY, as counts_of counts it; SIS names listed
                            seen["hd"][f"{st['f_hz'] / 1e6:.1f}"] += 1
                            if (st.get("hd") or {}).get("sis_name"): hd_names[f"{st['f_hz'] / 1e6:.1f}"].add(st["hd"]["sis_name"])
                elif s.get("kind") == "tv" and "ch" in s:
                    tuned["tv"][s["ch"]] += 1
                    if s.get("class") in ("atsc1", "atsc3"): seen[s["class"]][s["ch"]] += 1
                    if s.get("class") == "atsc1" and str(s.get("atsc1_basis", "")).startswith("off-trend"): seen["atsc1_off_trend"][s["ch"]] += 1
    n_fm_caps = sum(1 for r in recs if any(s.get("kind") == "fm" for s in r["segments"]))
    print(f"\nover {len(rounds)} rounds ({len(recs)} captures, {len(skips)} skipped): each station, captures that counted it / captures that tuned it")
    for k in ("rds", "hd"):
        lst = sorted(seen[k].items(), key=lambda kv: (-kv[1], kv[0]))
        nm = (lambda a: (" " + "/".join(sorted(hd_names[a]))) if hd_names.get(a) else "") if k == "hd" else (lambda a: "")
        print(f"  {k}: {len(lst)} -- " + ", ".join(f"{a}{nm(a)} {v}/{n_fm_caps}" for a, v in lst))
    for k in ("atsc1", "atsc3"):
        lst = sorted(seen[k].items(), key=lambda kv: (-kv[1], kv[0]))
        print(f"  {k}: {len(lst)} -- " + ", ".join(f"ch{a} {v}/{tuned['tv'][a]}" for a, v in lst))
    if seen["atsc1_off_trend"]:
        print("  of the atsc1, counted on an OCCUPIED channel with the pilot off the receiver's trend (a precise offset?): "
              + ", ".join(f"ch{a} {v}/{tuned['tv'][a]}" for a, v in sorted(seen["atsc1_off_trend"].items())))
    if skips:
        print("  skipped: " + "; ".join(f"{r.get('iq_name')}: {r.get('skipped')}" for r in skips[-5:]))


# ------------------------------------------------------------------------------------------------------ the daemon
class Holder:
    """ONE held census raw across all items (the lead, 2026-12-22): link() -> the hardlink path, or None with the reason."""
    def __init__(self, workdir, ram_root):
        self.workdir = workdir; self.ram_root = os.path.abspath(ram_root) if ram_root else None; self.lock = threading.Lock(); self.busy = False
    def in_ram(self, path):
        return bool(self.ram_root) and os.path.abspath(path).startswith(self.ram_root + os.sep)
    def link(self, iq, meta):
        with self.lock:
            if self.busy: return None, "one census raw is already held"
            fr = shm_free_gb(os.path.dirname(iq))
            if fr is not None and fr < SHM_MIN_FREE_GB: return None, f"/dev/shm free {fr:.2f} GB < {SHM_MIN_FREE_GB} GB"
            dst = os.path.join(self.workdir, os.path.basename(iq)); dm = os.path.join(self.workdir, os.path.basename(meta))
            try:
                os.link(iq, dst); shutil.copyfile(meta, dm)
            except BaseException:
                for p in (dst, dm):
                    try: os.remove(p)
                    except OSError: pass
                raise
            self.busy = True
            return (dst, dm), None
    def release(self, paths):
        with self.lock:
            for p in paths:
                try: os.remove(p)
                except FileNotFoundError: pass
            self.busy = False


def is_fm_capture(meta):
    try: return any(87.5e6 <= float(s["fc_hz"]) <= 108.5e6 for s in json.load(open(meta))["segments"])
    except Exception: return False


def seed_eps_state(out_path, max_age_s=24 * 3600, now=None, log=print):
    """Seed EPS_STATE from this arm's own recent records (receiver offsets estimated within a capture), so a restart does not leave
    the next VHF capture, which has too few strong pilots of its own, with no offset.  MEASURED 2026-12-22 on TimeHat: bbgld's
    series cycle restarts this arm every 90 min, and each first VHF capture after it ran with none (6 of 18).  Reads only; no new file."""
    now = time.time() if now is None else now; n = 0
    try:
        with open(out_path, "rb") as fh:
            fh.seek(0, 2); at = max(0, fh.tell() - 400_000); fh.seek(at)
            lines = fh.read().decode(errors="replace").splitlines()[1 if at else 0:]     # a seek into the middle cuts the first line
    except OSError:
        return 0
    for l in lines:
        try: r = json.loads(l)
        except ValueError: continue
        if (r.get("receiver_offset_ppm") is not None and str(r.get("receiver_offset_source", "")).startswith("this capture")
                and now - (r.get("t_done") or 0) <= max_age_s):
            EPS_STATE[r.get("device") or "?"].append(float(r["receiver_offset_ppm"])); n += 1
    if n: log(f"receiver offset seeded from {n} recent records: " + ", ".join(f"{d} {np.median(v):+.3f} ppm" for d, v in EPS_STATE.items()))
    return n


def run(sock_path, out_path, prefixes, workdir, ram_root, log=print):
    if out_path: seed_eps_state(out_path, log=log)
    os.makedirs(workdir, exist_ok=True); os.makedirs(os.path.join(workdir, "nrsc5"), exist_ok=True)
    for fn in os.listdir(workdir):                       # a restart's leftovers: never held across a restart
        p = os.path.join(workdir, fn)
        if os.path.isfile(p): os.remove(p)
    holder = Holder(workdir, ram_root); q_fm, q_tv = queue.Queue(), queue.Queue(); seen = collections.deque(maxlen=128)
    def skip(cap, why):
        log(f"SKIP {os.path.basename(cap.get('iq', '?'))}: {why}")
        if out_path:
            append_record(out_path, {"arm": ARM_NAME, "version": VERSION, "iq_name": os.path.basename(cap.get("iq", "")), "item": cap.get("item"), "skipped": why, "t": time.time()})
    def fm_worker():
        while True:
            cap, paths, held = q_fm.get()
            try:
                if not os.path.exists(paths[0]): skip(cap, "expired before it was read")
                else: process(paths[0], paths[1], out_path, os.path.join(workdir, "nrsc5"), held=held, log=log)
            except Exception as e: skip(cap, ("expired while it was read" if not os.path.exists(paths[0]) else "fault") + f": {type(e).__name__}: {e}")
            finally:
                if held: holder.release(paths)
    def tv_worker():
        while True:
            cap = q_tv.get()
            try:
                if not os.path.exists(cap["iq"]): skip(cap, "expired before it was read")
                else: process(cap["iq"], cap["meta"], out_path, os.path.join(workdir, "nrsc5"), held=False, log=log)
            except Exception as e: skip(cap, ("expired while it was read" if not os.path.exists(cap["iq"]) else "fault") + f": {type(e).__name__}: {e}")
    threading.Thread(target=fm_worker, daemon=True).start(); threading.Thread(target=tv_worker, daemon=True).start()
    while True:
        try:
            c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.connect(sock_path); f = c.makefile("r")
            c.sendall((json.dumps({"hello": {"observer": ARM_NAME, "version": VERSION, "arms": []}}) + "\n").encode())
            c.sendall((json.dumps({"subscribe": {"all": True}}) + "\n").encode())
            log(f"connected to {sock_path}; items {prefixes}; out {out_path}; work {workdir}")
            for line in f:
                cap = json.loads(line).get("capture")
                if not cap or not cap.get("ok") or not cap.get("iq") or not cap.get("meta"): continue
                if not any(str(cap.get("item", "")).startswith(p) for p in prefixes) or cap["iq"] in seen: continue
                seen.append(cap["iq"])
                if not is_fm_capture(cap["meta"]): q_tv.put(cap); continue
                if not holder.in_ram(cap["iq"]): q_fm.put((cap, (cap["iq"], cap["meta"]), False)); continue
                try: paths, why = holder.link(cap["iq"], cap["meta"])
                except FileNotFoundError: paths, why = None, "expired before it could be linked"
                except OSError as e: paths, why = None, f"link failed: {type(e).__name__}: {e}"
                if paths: q_fm.put((cap, paths, True))
                else: skip(cap, why)
            log("bbgld closed the connection; retry in 5 s"); time.sleep(5)
        except Exception as e:
            log(f"bbgld connection fault: {type(e).__name__}: {e}; retry in 5 s"); time.sleep(5)


# ------------------------------------------------------------------------------------------------------ selftest
def _selftest():
    from scipy.signal import resample_poly
    import atsc3_boot as B
    rng = np.random.default_rng(3); fs = 6e6
    # 1. call signs and channel identification
    for call in ("WBEZ", "WXRT", "KBCS", "WAAA", "KZZZ"): assert pi_to_call(call_to_pi(call)) == call, call
    assert pi_to_call(0x57CD) == "WBEZ" and pi_to_call(0x0FFF) is None and pi_to_call(0x9950) is None
    assert tv_channel_center(206.6e6) == (12, 207e6) and tv_channel_center(207.0e6) == (12, 207e6) and tv_channel_center(472.6e6) == (14, 473e6)
    assert tv_channel_center(604.6e6) == (36, 605e6) and tv_channel_center(56.6e6) == (2, 57e6) and tv_channel_center(100.0e6) is None
    print("calls and channels OK", flush=True)
    # 2. TV: one tune per case, 0.25 s of noise at 6 MS/s, 0.4 MHz below ch 22 (521 MHz)
    fc = 521e6 - TUNE_BELOW_HZ; n = int(0.25 * fs); k = np.arange(n)
    noise = lambda: ((rng.normal(size=n) + 1j * rng.normal(size=n)) * 0.01).astype(np.complex64)
    fp = 521e6 - 3e6 + PILOT_OFF_HZ
    def tone(f, amp): return (amp * np.exp(2j * np.pi * (f - fc) * k / fs)).astype(np.complex64)
    def comb(amp, through):
        z = np.zeros(n, np.complex64)
        for j in range(-80, 81):
            fk = through + j * COMB_HZ
            if abs(fk - fc) < 0.43 * fs: z += tone(fk, amp)
        return z
    empty = analyse_tv(noise(), fs, fc)
    pil = analyse_tv(noise() + tone(fp + 1234.0, 0.02), fs, fc)                         # a pilot ~ +38 dB over the noise bins
    cmb = analyse_tv(noise() + comb(0.01, fp + 1234.0), fs, fc)                         # a comb line ON the pilot frequency, no station
    both = analyse_tv(noise() + comb(0.004, fp + 1234.0) + tone(fp + 1234.0, 0.05), fs, fc)   # a real pilot 22 dB over a comb through it
    print(f"  TV empty: pilot {empty['pilot']['db']} dB found {empty['pilot']['found']}; pilot: {pil['pilot']['db']} dB family {pil['pilot']['comb_family_db']} found {pil['pilot']['found']}; "
          f"comb alone: {cmb['pilot']['db']} dB family {cmb['pilot']['comb_family_db']} is_comb {cmb['pilot']['is_comb']}; pilot over comb: {both['pilot']['db']} dB family {both['pilot']['comb_family_db']} found {both['pilot']['found']}", flush=True)
    assert not empty["pilot"]["found"] and empty["pilot"]["db"] < PILOT_MIN_DB, empty
    assert pil["pilot"]["found"] and abs(pil["pilot"]["f_off_hz"] - 1234.0) < 2 * pil["rbw_hz"], pil
    assert cmb["pilot"]["is_comb"] and not cmb["pilot"]["found"] and cmb["pilot"]["db"] >= PILOT_MIN_DB, ("the comb guard must FIRE on a comb line at the pilot", cmb)
    assert both["pilot"]["found"] and not both["pilot"]["is_comb"], ("a real pilot over a comb must pass", both)
    assert empty["bootstraps"] == 0 and pil["bootstraps"] == 0 and cmb["bootstraps"] == 0
    # 3. ATSC 3.0: two bootstrap symbols 0 at 6.144 MS/s, resampled to 6 MS/s, on the channel centre (+0.4 MHz from the tune)
    s0 = B.sym0_with_cp(); z = np.zeros(int(0.25 * B.FS_BS), np.complex64)
    for p0 in (200_000, 200_000 + 1_514_000 // 2): z[p0:p0 + s0.size] += s0 * 0.05
    z6 = resample_poly(z, 125, 128).astype(np.complex64)[:n]; z6 = (z6 * np.exp(2j * np.pi * TUNE_BELOW_HZ * np.arange(z6.size) / fs)).astype(np.complex64)
    a3 = analyse_tv(noise()[:z6.size] + z6, fs, fc)
    print(f"  TV ATSC 3.0: {a3['bootstraps']} bootstraps q {a3['bootstrap_q']} spacing {a3.get('bootstrap_spacing_ms')} ms", flush=True)
    assert a3["bootstraps"] == 2 and abs(a3["bootstrap_spacing_ms"][0] - 757_000 / B.FS_BS * 1e3) < 0.01, a3
    # 4. classification: the floor is the quietest channel of the band, the class follows
    segs = [dict(empty, kind="tv"), dict(pil, kind="tv", ch=23), dict(a3, kind="tv", ch=24), dict(cmb, kind="tv", ch=25)]
    for s_ in segs: s_.pop("_psd", None)
    classify_tv(segs); cl = [s["class"] for s in segs]
    assert cl == ["empty", "atsc1", "atsc3", "empty"], cl
    c = counts_of([{"segments": segs}]); assert (c["atsc1"], c["atsc3"], c["tv_channels"]) == (1, 1, 4), c
    print(f"TV OK: empty/pilot/comb-alone/pilot-over-comb/bootstrap judged {cl}; the comb guard fired on its own case and passed a real pilot over a comb", flush=True)
    # 4b. census2: the receiver-offset judge.  Three strong pilots on the receiver's trend (+4.2 ppm), a strong SPUR 19 kHz off on a
    #     channel that also carries a WEAK on-trend pilot, and a channel with only a spur 12 kHz off.  The offset must come from the
    #     three, the weak pilot must be found by the predicted-frequency search, and the lone spur must be an off-trend line, not ATSC 1.0
    eps_true = 4.2
    def chan(ch, parts):
        c = 473e6 + 6e6 * (ch - 14); fc_ = c - TUNE_BELOW_HZ; fp_ = c - 3e6 + PILOT_OFF_HZ
        z = noise()
        for df, amp in parts: z = z + (amp * np.exp(2j * np.pi * (fp_ + df - fc_) * k / fs)).astype(np.complex64)
        return analyse_tv(z, fs, fc_), fp_
    js = []
    for ch, parts in ((19, [("t", 0.02)]), (20, [("t", 0.02)]), (21, [("t", 0.02)]), (22, [(-19e3, 0.02), ("t", 3e-4)]), (23, [(12e3, 0.02)])):
        c = 473e6 + 6e6 * (ch - 14); fp_ = c - 3e6 + PILOT_OFF_HZ
        r_, _ = chan(ch, [(fp_ * eps_true * 1e-6 if df == "t" else df, amp) for df, amp in parts]); js.append(dict(r_, kind="tv"))
    eps, src = judge_pilots(js)
    got = [(s_["ch"], s_["pilot"]["found"], s_["pilot"]["off_trend_line"], s_["pilot"]["pred"]["db"]) for s_ in js]
    print(f"  judge: receiver offset {eps:+.3f} ppm ({src}); (ch, found, off-trend line, pred dB) {got}", flush=True)
    assert abs(eps - eps_true) < 0.1 and src.startswith("this capture (3 of 5"), (eps, src)
    assert [g[1] for g in got] == [True, True, True, True, False] and [g[2] for g in got] == [False, False, False, False, True], got
    assert all("_psd" not in s_ for s_ in js), "the private PSD must not reach the record"
    occd = [dict(js[4], band="uhf", occ_db=js[4]["occ_db"] + 9.0), dict(js[4], band="uhf"), dict(js[0], band="uhf", occ_db=js[0]["occ_db"] - 1.0)]
    occd[0]["ch"], occd[1]["ch"], occd[2]["ch"] = 30, 31, 19
    classify_tv(occd)
    assert [x["class"] for x in occd] == ["atsc1", "empty", "atsc1"] and occd[0]["atsc1_basis"].startswith("off-trend") and occd[2]["atsc1_basis"].startswith("pilot on"), [(x["class"], x.get("atsc1_basis")) for x in occd]
    assert counts_of([{"segments": [dict(x, kind="tv") for x in occd]}])["atsc1_off_trend"] == 1
    js2 = [dict(chan(23, [(12e3, 0.02)])[0], kind="tv")]; e2, s2 = judge_pilots(js2)
    assert e2 is None and js2[0]["pilot"]["unverified"] and js2[0]["pilot"]["found"], ("with no offset the wide rule stands, marked unverified", js2[0]["pilot"])
    e3, s3 = judge_pilots([dict(chan(23, [(12e3, 0.02)])[0], kind="tv")], eps_hint_ppm=eps_true); assert e3 == eps_true and s3.startswith("earlier")
    with tempfile.TemporaryDirectory() as td_:                 # census4: the offset memory survives a restart through the arm's own records
        op = os.path.join(td_, "census.jsonl"); t_ = time.time()
        with open(op, "w") as fh:
            for v, src_, age in ((4.25, "this capture (7 of 8 strong pilots)", 600), (4.27, "this capture (6 of 7 strong pilots)", 300),
                                 (9.99, "earlier captures on this receiver", 200), (8.88, "this capture (3 of 3 strong pilots)", 90000)):
                fh.write(json.dumps({"device": "airspy-T", "receiver_offset_ppm": v, "receiver_offset_source": src_, "t_done": t_ - age}) + "\n")
            fh.write("{not json\n")
        EPS_STATE.pop("airspy-T", None); n_ = seed_eps_state(op, now=t_, log=lambda *a: None)
        assert n_ == 2 and list(EPS_STATE["airspy-T"]) == [4.25, 4.27], (n_, list(EPS_STATE["airspy-T"]))
        EPS_STATE.pop("airspy-T", None)
    fpA = 503e6 - 3e6 + PILOT_OFF_HZ                            # two receivers in one round: the offset-less record must take ITS receiver's
    segA = {"kind": "tv", "ch": 19, "band": "uhf", "centre_hz": 503e6, "occ_db": -60.0,
            "pilot": {"db": 30.0, "f_off_hz": round(fpA * 4.25e-6, 1), "found": True, "unverified": True, "is_comb": False, "comb_family_db": 0.5}}
    rr_ = [{"device": "A", "receiver_offset_ppm": 4.25, "segments": []}, {"device": "B", "receiver_offset_ppm": -10.0, "segments": []},
           {"device": "B", "receiver_offset_ppm": -10.2, "segments": []}, {"device": "A", "receiver_offset_ppm": None, "segments": [segA]}]
    rejudge_round(rr_)
    assert rr_[3]["receiver_offset_ppm"] == 4.25 and segA["pilot"]["found"] and not segA["pilot"]["off_trend_line"], (rr_[3].get("receiver_offset_ppm"), segA["pilot"])
    print("  per-receiver re-judge OK: an offset-less record took its own receiver's +4.25 ppm, not the round's median of two crystals (-10.0)", flush=True)
    # 4c. the 64 kHz family: a comb whose lines are only the ODD harmonics (64 kHz apart, as at low harmonic numbers), one of them ON
    #     the pilot frequency.  A 32 kHz-only family would let it through; the larger of the two must flag it
    fc8 = 183e6 - TUNE_BELOW_HZ; fp8 = 183e6 - 3e6 + PILOT_OFF_HZ; z = noise()
    for j in range(-45, 46):
        fk = fp8 + j * 2 * COMB_HZ
        if abs(fk - fc8) < 0.43 * fs: z = z + (0.01 * np.exp(2j * np.pi * (fk - fc8) * k / fs)).astype(np.complex64)
    c64 = analyse_tv(z, fs, fc8)["pilot"]; c64.pop("_psd", None)
    print(f"  64 kHz comb on the pilot: line {c64['db']} dB, family 32k {c64['comb_family_32k_db']} 64k {c64['comb_family_64k_db']}, is_comb {c64['is_comb']}", flush=True)
    would32 = c64["comb_family_32k_db"] >= COMB_FAMILY_DB and c64["db"] - c64["comb_family_32k_db"] < PILOT_OVER_COMB_DB
    assert c64["is_comb"] and not c64["found"] and not would32, ("the 64 kHz family must catch what the 32 kHz one alone misses", c64)
    print("judge OK: offset from three agreeing pilots, a weak on-trend pilot found under a spur, a lone spur an off-trend line; no offset -> wide rule, unverified; a hint used; the 64 kHz family caught an odd-only comb the 32 kHz family missed", flush=True)
    # 5. RDS summary on hand-made groups: PI by majority, PS by segment, the 2-group rule
    pi = call_to_pi("WXRT"); ps = "WXRT-FM "
    g = [(i, [pi, (0 << 12) | (i % 4), 0, (ord(ps[2 * (i % 4)]) << 8) | ord(ps[2 * (i % 4) + 1])]) for i in range(9)] + [(99, [0x1234, 0x2000, 0, 0])]
    s = rds_summary(g); assert s["rds"] and s["pi"] == f"{pi:04X}" and s["call"] == "WXRT" and s["ps"] == ps and s["pi_groups"] == 9 and s["other_pis"] == {"1234": 1}, s
    assert not rds_summary(g[:1])["rds"] and rds_summary([])["n_groups"] == 0
    print(f"RDS summary OK: {s['call']} '{s['ps']}' from {s['pi_groups']} groups; one group is not RDS", flush=True)
    rr = {"segments": [{"kind": "fm", "stations": [{"f_hz": 90_900_000, "level_db": 29.1, "rds": True, "pi": "4C5A"}, {"f_hz": 91_700_000, "level_db": 13.4, "rds": True, "pi": "4C5A"},
                                                    {"f_hz": 94_300_000, "level_db": 10.7, "rds": True, "pi": "5A1B"}]}]}
    dedupe_rds(rr); cc = counts_of([rr]); st2 = rr["segments"][0]["stations"]
    assert st2[1].get("pi_copy_of") == 90_900_000 and "pi_copy_of" not in st2[0] and "pi_copy_of" not in st2[2] and (cc["rds"], cc["rds_freqs"]) == (2, 3), (st2, cc)
    print("RDS dedupe OK: one PI on two frequencies counts once, at its strongest; 2 PIs on 3 frequencies", flush=True)
    # 6. end to end through a fake RAM-spool capture: an FM segment (a synthetic RDS station) and a TV segment, an int16 raw;
    #    the holder's one-raw rule, the free-space gate and the punch
    import rdsct
    wd = tempfile.mkdtemp(prefix="census_selftest_", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    try:
        xf, truth, _ = rdsct.synth(fs=2.4e6, secs=6.0, f_off=0.0, ct_error=0.0, snr_db=30.0)
        xf = resample_poly(xf, 5, 2).astype(np.complex64)                            # to 6 MS/s
        fcf = 98.0e6; st_f = 98.3e6; xf = (xf * np.exp(2j * np.pi * (st_f - fcf) * np.arange(xf.size) / fs)).astype(np.complex64)
        nt = int(0.75 * fs); kt = np.arange(nt)
        xt = ((rng.normal(size=nt) + 1j * rng.normal(size=nt)) * 0.01 + 0.02 * np.exp(2j * np.pi * (fp - fc) * kt / fs)).astype(np.complex64)
        # the synthetic's own noise fills only its 2.4 MS/s band; extend that floor, at its measured density, across the whole 6 MS/s
        # band (else every channel near the station reads high against an empty band's median and "counts" as a station)
        nfx = 1 << 20; Pf = np.abs(np.fft.fft(xf[:nfx])) ** 2; ff = np.fft.fftfreq(nfx, 1 / fs)
        sig = np.sqrt(np.median(Pf[(np.abs(ff - (st_f - fcf)) > 0.6e6) & (np.abs(ff - (st_f - fcf)) < 1.0e6)]) / nfx / np.log(2.0) / 2)
        xf = xf + ((rng.normal(size=xf.size) + 1j * rng.normal(size=xf.size)) * sig).astype(np.complex64)
        x = np.concatenate([xf, xt]); sc = 0.25 / np.max(np.abs(x)); v = np.empty(2 * x.size, np.int16)
        v[0::2] = np.round(x.real * sc * 32767); v[1::2] = np.round(x.imag * sc * 32767)
        iq = os.path.join(wd, "20261222T050000_airspy-SELFTEST_census-test.cs16"); v.tofile(iq)
        side = {"capture_id": "selftest", "item": "census-test", "rate_hz": fs, "sample_type": "INT16_IQ", "device": "airspy-SELFTEST", "iq_name": os.path.basename(iq),
                "segments": [{"i": 0, "role": "X-fm98", "fc_hz": fcf, "start": 0, "end": int(xf.size), "lna": 11, "mixer": 8, "vga": 5},
                             {"i": 1, "role": "X-ch22", "fc_hz": fc, "start": int(xf.size), "end": int(x.size)}],
                "levels": [{"i": 0, "peak": 0.25, "rms": 0.05, "clip_frac": 0.0}]}
        meta = os.path.join(wd, os.path.basename(iq)[:-5] + ".json"); json.dump(side, open(meta, "w"))
        work = os.path.join(wd, "work"); os.makedirs(os.path.join(work, "nrsc5"))
        h = Holder(work, wd); (liq, lmeta), why = h.link(iq, meta); assert why is None and os.stat(liq).st_ino == os.stat(iq).st_ino
        assert h.link(iq, meta) == (None, "one census raw is already held"), "a second raw must not be held"
        os.remove(iq)                                                                 # bbgld's TTL: its name goes, the link keeps the data
        out = os.path.join(wd, "census.jsonl"); logs = []
        rec = process(liq, lmeta, out, os.path.join(work, "nrsc5"), held=True, log=logs.append)
        fm = rec["segments"][0]; st = [s for s in fm["stations"] if s["f_hz"] == int(st_f)][0]
        print(f"  e2e: {logs[-1]}", flush=True)
        print(f"  e2e: 98.3 MHz level {st['level_db']} dB, RDS {st.get('rds')} PI {st.get('pi')} groups {st.get('pi_groups')}; ch22 class {rec['segments'][1].get('class')}; punched {[s['punched'] for s in rec['segments']]}", flush=True)
        assert st.get("rds") and st["pi"] == "1234", st
        assert rec["counts"]["fm_stations"] == 1, ("one synthetic station must count as ONE FM station", rec["counts"], [(x['f_hz'], x['level_db']) for x in fm['stations'] if x['level_db'] >= FM_LEVEL_DB])
        assert rec["segments"][1]["pilot"]["found"] and rec["counts"]["rds"] == 1 and rec["counts"]["atsc1"] == 1, rec["counts"]
        assert all(s["punched"] for s in rec["segments"]) and os.stat(liq).st_blocks * 512 <= 4096 and os.path.getsize(liq) == v.nbytes, ("the punch must free the pages (a partial last page may stay) and keep the size", os.stat(liq).st_blocks, v.nbytes)
        assert json.loads(open(out).read().splitlines()[-1])["counts"] == rec["counts"]
        h.release([liq, lmeta]); assert not os.path.exists(liq) and h.busy is False
        global SHM_MIN_FREE_GB
        keep = SHM_MIN_FREE_GB; SHM_MIN_FREE_GB = 1e6; v.tofile(iq)
        try: r2 = h.link(iq, meta)
        finally: SHM_MIN_FREE_GB = keep
        assert r2[0] is None and "free" in r2[1], ("the free-space gate must FIRE", r2)
        assert Holder(work, os.path.join(wd, "elsewhere")).in_ram(iq) is False and h.in_ram(iq)
        print(f"e2e OK: a fake RAM-spool capture held by hardlink after its spool name went, FM + TV decoded and counted, both segments punched "
              f"(at most one partial page left, size kept); a second raw refused while one is held; the free-space gate fired on its own case", flush=True)
    finally:
        shutil.rmtree(wd, ignore_errors=True)
    print("selftest PASS", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sock", default="/run/bbgld/bbgad.sock"); ap.add_argument("--out", default="/var/lib/bbgld/census.jsonl")
    ap.add_argument("--items", default="census", help="comma-separated item-id prefixes")
    ap.add_argument("--work", default="/dev/shm/bbgad-census"); ap.add_argument("--ram-spool", default="/dev/shm/bbgld-spool")
    ap.add_argument("--summary", metavar="CENSUS_JSONL"); ap.add_argument("--round-s", type=float, default=1800.0)
    ap.add_argument("--round-offset-s", type=float, default=1500.0, help="rounds start this far into the grid (default: a minute before census-fm's +1560 s)")
    ap.add_argument("--file", metavar="CAPTURE"); ap.add_argument("--meta", metavar="SIDECAR", help="with --file: the sidecar, if not beside the raw")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return _selftest()
    if a.summary: return summary(a.summary, a.round_s, a.round_offset_s)
    if a.file:
        wd = tempfile.mkdtemp(prefix="census_file_", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
        try: process(a.file, a.meta or (os.path.splitext(a.file)[0] + ".json"), a.out if a.out != "/var/lib/bbgld/census.jsonl" else None, wd, held=False)
        finally: shutil.rmtree(wd, ignore_errors=True)
        return
    os.nice(int(os.environ.get("CENSUS_NICE", "19")))      # the census yields to every other process on the host (the arms, bbgld)
    run(a.sock, a.out, [p for p in a.items.split(",") if p], a.work, a.ram_spool, log=lambda m: print(m, flush=True))


if __name__ == "__main__":
    main()
