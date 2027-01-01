#!/usr/bin/env python3
"""RTCM 3 framing for BBG's message 1313 (Bob, 2026-10-05: one number, sub-typed, until public infrastructure exists).

Frame: 0xD3 | 6 reserved bits + 10-bit length | payload | CRC-24Q (the RTCM 3 / Qualcomm polynomial 0x1864CFB).
Payload: 12-bit message number (1313) | 8-bit sub-type | 8-bit sub-type version | body.
Sub-types (docs/design/inter-clock-exchange-over-ntrip.md §3): 1 BBG-OBS, 2 BBG-SIGCORR (was BBG-TXC: a SigNetCorr or SigLocalCorr, flagged), 3 BBG-HB.  All three are defined.
Bodies are fixed-layout big-endian (struct), version-tagged, parsed by us -- pyrtcm returns type + raw payload, which is
all we rely on (PePPAR-Fix's production pattern).  Positions are never encoded (a NEVER row).
"""

# Shared "recent" span (Survey, 2027-01-02; one constant, two importers, so the producer side and the consumer side
# cannot drift apart).  A clock is CURRENTLY CONTRIBUTING to a SigNetCorr (counts in n_clocks, appears in used_clocks)
# if it observed the channel within the last RECENT_SLOTS solve slots; bbgad_signet's self-derived rule asks the same
# question from the consumer side with one slot of slack.  bbgnd.py and bbgad_signet.py import these.
SLOT_S = 240.0
RECENT_SLOTS = 16
RECENT_S = (RECENT_SLOTS + 1) * SLOT_S
import json, math, struct

MSG = 1313
SUB_OBS, SUB_SIGCORR, SUB_HB = 1, 2, 3
PHASES = ["STARTING", "ACQUIRING", "LOCKED", "HOLDOVER", "RECOVERING", "CALIBRATING"]   # executive MODES (renamed 2026-10-06)
# Wire-compatible: the heartbeat carries the INDEX, unchanged.  Old names are accepted on encode.
_OLD = {"COLD": "STARTING", "ACQUIRE": "ACQUIRING", "STEADY": "LOCKED", "RECOVER": "RECOVERING", "CALIBRATE": "CALIBRATING"}


def crc24q(data):
    crc = 0
    for b in data:
        crc ^= b << 16
        for _ in range(8):
            crc <<= 1
            if crc & 0x1000000: crc ^= 0x1864CFB
    return crc & 0xFFFFFF


def frame(payload):
    if len(payload) > 1023: raise ValueError("RTCM 3 payload > 1023 bytes")
    head = bytes([0xD3, (len(payload) >> 8) & 0x03, len(payload) & 0xFF])
    return head + payload + crc24q(head + payload).to_bytes(3, "big")


def payload(sub, ver, body):
    # 12-bit type then 4 bits of the sub-type's high nibble ... keep it byte-aligned: 16 bits = type<<4 | 0, then sub, ver
    return struct.pack(">HBB", MSG << 4, sub, ver) + body


def parse_frames(buf):
    """Yield (payload, consumed_up_to) for every valid frame in buf; skips garbage and bad CRCs."""
    i = 0; out = []
    while True:
        j = buf.find(b"\xd3", i)
        if j < 0 or len(buf) - j < 6: break
        if buf[j + 1] & 0xFC:                       # the 6 reserved bits must be zero: not a frame start
            i = j + 1; continue
        n = ((buf[j + 1] & 0x03) << 8) | buf[j + 2]
        if len(buf) - j < 3 + n + 3: break
        f = buf[j: j + 3 + n + 3]
        if crc24q(f[:-3]) == int.from_bytes(f[-3:], "big"):
            out.append(f[3:-3]); i = j + 3 + n + 3
        else:
            i = j + 1
    return out, i


def msg_number(p):
    return struct.unpack(">H", p[:2])[0] >> 4


# --- BBG-HB (sub-type 3, version 1) ---------------------------------------------------------------------------------
HB_FMT = ">16sqIB7sBffH"   # reporter, gps_ns since GPS epoch (int64), gps_week-free; phase idx; code hash; flags; extint_age; phase_rms_ns; arms


def hb_encode(reporter, gps_ns, phase, code, extint_age_s, phase_rms_ns, n_arms, flags=0):
    body = struct.pack(HB_FMT, reporter.encode()[:16], int(gps_ns), 0, PHASES.index(_OLD.get(phase, phase)) if _OLD.get(phase, phase) in PHASES else 255,
                       (code or "?").encode()[:7], flags, float(extint_age_s if extint_age_s is not None else -1),
                       float(phase_rms_ns if phase_rms_ns is not None else -1), n_arms)
    return frame(payload(SUB_HB, 1, body))


def hb_decode(p):
    assert msg_number(p) == MSG
    sub, ver = p[2], p[3]
    if sub != SUB_HB or ver != 1: return None
    r, g, _w, ph, code, fl, age, rms, na = struct.unpack(HB_FMT, p[4:4 + struct.calcsize(HB_FMT)])
    return {"reporter": r.rstrip(b"\0").decode(), "gps_ns": g, "mode": PHASES[ph] if ph < len(PHASES) else "?", "phase": PHASES[ph] if ph < len(PHASES) else "?",
            "code": code.rstrip(b"\0").decode(), "flags": fl, "extint_age_s": age, "phase_rms_ns": rms, "arms": na}


# --- BBG-OBS (sub-type 1, version 1) -- one PN511 segment observation, exactly the per-session log row -------------
# ⚠ RAW-ARRIVAL DATA: with public transmitter sites it locates the sender (exchange design §9).  It travels ONLY on a
# clock's "<clock>-OBS" upload mount, which the caster serves to bbgnd alone.  No position is ever encoded.
OBS_FMT = ">16sIdBBBB" + "f" * 13 + "IIHHd"
OBS_FLOATS = ("y_ns", "sigma_ns", "peak", "control", "hw_ns", "tauA_ns", "eps_ppb", "eps_b_ppb", "closure_ns",
              "gain_db", "adc_peak", "station_rate_ppb", "z_ns")
OBS_COLS = ("host", "slot240", "t_session_start", "channel", "detected", "epoch_ok", "retunes_before") + OBS_FLOATS + \
           ("sA", "sU", "fields", "rate_fields", "fc_hz")


def _f(v):
    try:
        return float(v) if v not in (None, "") else float("nan")
    except ValueError:
        return float("nan")


def _i(v, d=0):
    try:
        return int(float(v)) if v not in (None, "") else d
    except ValueError:
        return d


def obs_encode(row):
    """row: a pn511-obs log row (dict of strings or numbers).  Returns one framed 1313/OBS message."""
    eo = row.get("epoch_ok", ""); eo = 255 if eo in (None, "") else _i(eo)
    body = struct.pack(OBS_FMT, str(row.get("host", "")).encode()[:16], _i(row.get("slot240")), _f(row.get("t_session_start")),
                       _i(row.get("channel")), _i(row.get("detected")), eo, _i(row.get("retunes_before"), 255),
                       *[_f(row.get(k)) for k in OBS_FLOATS],
                       _i(row.get("sA")), _i(row.get("sU")), _i(row.get("fields")), _i(row.get("rate_fields")), _f(row.get("fc_hz")))
    return frame(payload(SUB_OBS, 1, body))


def obs_decode(p):
    """-> dict with the log's column names (missing values as ''), or None if not an OBS v1 payload."""
    if msg_number(p) != MSG or p[2] != SUB_OBS or p[3] != 1: return None
    v = struct.unpack(OBS_FMT, p[4:4 + struct.calcsize(OBS_FMT)])
    host, slot, t, ch, det, eo, ret = v[:7]; fl = v[7:7 + len(OBS_FLOATS)]; sA, sU, nf, nrf, fc = v[7 + len(OBS_FLOATS):]
    nz = lambda x: "" if x != x else repr(round(x, 6))
    d = {"host": host.rstrip(b"\0").decode(errors="replace"), "slot240": str(slot), "t_session_start": repr(t), "channel": str(ch),
         "detected": str(det), "epoch_ok": "" if eo == 255 else str(eo), "retunes_before": "" if ret == 255 else str(ret),
         "sA": str(sA), "sU": str(sU), "fields": str(nf), "rate_fields": str(nrf), "fc_hz": nz(fc)}
    d.update({k: nz(x) for k, x in zip(OBS_FLOATS, fl)})
    return d


# --- BBG-SIGCORR (sub-type 2, version 1) -- a SigNetCorr (from bbgnd) or SigLocalCorr (from a clock) for one SigClock ----
# The SigClock's phase (theta, in the observable's own units -- for PN511 the field-train phase mod the 15.625 us comb cell,
# against UTC via GPS) and rate, PREDICTED to `epoch`, with uncertainties.  Position-free by construction (exchange §9):
# geometry is either removed by bbgnd (flag bit 0) or, until site positions are loaded there, theta is RELATIVE to the
# named reference site (flag bit 1) and a receiving clock calibrates its own constant while it has GNSS.
SIGCORR_FMT = ">B16sHBqdffffBB8s"
SIGCORR_NET, SIGCORR_LOCAL = 1, 0
OBSERVABLES = {1: "PN511", 2: "ATSC pilot"}
FLAG_GEOMETRY_REMOVED, FLAG_REF_RELATIVE = 1, 2


def sigcorr_encode(sig_id, channel, observable, epoch_gps_ns, theta_ns, omega_ns_s, sd_theta_ns, sd_omega_ns_s, cov,
                   n_clocks, flags, ref, source=SIGCORR_NET):
    body = struct.pack(SIGCORR_FMT, source, sig_id.encode()[:16], channel, observable, int(epoch_gps_ns), float(theta_ns),
                       float(omega_ns_s), float(sd_theta_ns), float(sd_omega_ns_s), float(cov), n_clocks, flags, ref.encode()[:8])
    return frame(payload(SUB_SIGCORR, 1, body))


def sigcorr_decode(p):
    if msg_number(p) != MSG or p[2] != SUB_SIGCORR or p[3] != 1: return None
    src, sid, ch, obs, ep, th, om, sdt, sdo, cv, n, fl, ref = struct.unpack(SIGCORR_FMT, p[4:4 + struct.calcsize(SIGCORR_FMT)])
    return {"kind": "SigNetCorr" if src == SIGCORR_NET else "SigLocalCorr", "sigclock": sid.rstrip(b"\0").decode(), "channel": ch,
            "observable": OBSERVABLES.get(obs, str(obs)), "epoch_gps_ns": ep, "theta_ns": th, "omega_ns_s": om,
            "sd_theta_ns": sdt, "sd_omega_ns_s": sdo, "cov": cv, "n_clocks": n, "geometry_removed": bool(fl & FLAG_GEOMETRY_REMOVED),
            "ref_relative": bool(fl & FLAG_REF_RELATIVE), "ref": ref.rstrip(b"\0").decode()}


# --- BBG-SIGCORR (sub-type 2, VERSION 2) -- a SigClock whose observable is a MARK on a LABEL GRID (2026-12-18) ---------
# For the no-GNSS cold start (docs/design/bbgld-cold-start-from-hd-radio.md, "Interfaces").  One number per SigClock:
# theta = B = arrival(GPS) - t(label), in ns, a double: NOT reduced mod anything, because a split into whole periods plus a
# remainder is a rounding convention a producer and a consumer could apply differently (an edge 0.73 s off the grid sits
# 13 ms from HD's half-frame boundary).  `epoch` is the last CONFIRMING observation (re-measured, no step), never the last
# change; `bbgnd_now` is stamped on every message, so age = bbgnd_now - epoch needs no local clock (a no-NTP consumer's
# REALTIME is not a clock).  The period is an exact RATIONAL in ns so no consumer re-derives it; grid_phase is the label
# grid's phase mod the period on the LABELS' scale, the grid the published B was defined on (0 for HD by the ALFN's
# definition; for an ATSC 3.0 station its time field's grid: a3:rf12 96000000/9 ns on TAI since 1970, 2026-12-20).
# Version 1 stays for PN511 and the pilot.  sigcorr_decode() is UNCHANGED and still refuses version 2, so a v1 consumer
# (bbgad_signet) can never ingest a mark-on-grid SigClock as a PN511 one.
SIGCORR2_FMT = ">B16sIBqddfffBB8sQIdHqq"
OBS_HD_FRAME, OBS_ATSC3_BOOT = 3, 4
OBSERVABLES.update({OBS_HD_FRAME: "HD frame", OBS_ATSC3_BOOT: "ATSC3 bootstrap"})
FLAG_STEP_PENDING, FLAG_UNLOCKED = 4, 8       # a step seen and not re-confirmed: DO NOT USE; HD lock bit 0: no mark-only use
FLAG_LABEL_FREE = 16                           # theta is B mod period, from label-free marks (RF12's bootstrap grid): it
                                               # checks a label against the grid and can NEVER supply a whole-frame label
THETA_MAX_NS = 2.0 ** 53                       # VERSION 2 ONLY: beyond ~104 days a double no longer resolves 1 ns: refuse, never round

# --- BBG-SIGCORR (sub-type 2, VERSION 3) -- theta as WHOLE SECONDS plus NANOSECONDS (Bob, 2026-12-19 02:55Z) ------------
# Same body as version 2 except theta: int64 whole seconds (floor) + double nanoseconds in [0, 1e9).  A station bias of any
# size travels to 1 ns and better (the double's resolution inside a second is ~1e-7 ns): the first whole HD publication
# (B 3.16e17 ns on the 1980-epoch label, 2026-12-18) and one HD exciter (a counter near the year 2000, B about
# 8.5e17 ns, 2026-12-19 02:08Z) were both refused by the version-2 guard, and Bob's word is that the dynamic range is needed, not
# the guard.  The decoder returns theta_ns as an EXACT Fraction for version 3 (a float for version 2), so a consumer must keep
# its arithmetic exact: Fraction + float is a float again, and 8.5e17 + 12.3 in a double is 8.5e17 to 128 ns.
# Transition: sigcorr2_decode() takes versions 2 AND 3; the encoder emits 3 unless version=2 is asked for.  Deploy the
# consumers (bbgad_remote on the hosts) before bbgnd emits 3, or a consumer still on the old decoder skips every frame.
SIGCORR3_FMT = ">B16sIBqqddfffBB8sQIdHqq"
SIGCORR_VERSIONS = (2, 3)
NS_PER_S = 10 ** 9


def split_theta_ns(theta_ns):
    """theta (int, float or Fraction, ns) -> (whole seconds int, floor; nanoseconds Fraction in [0, 1e9)).  Exact."""
    from fractions import Fraction
    th = Fraction(theta_ns)                               # Fraction(float) is exact; raises on NaN/inf
    s = th // NS_PER_S
    return int(s), th - s * NS_PER_S


def sigcorr2_encode(sig_id, freq_hz, observable, epoch_gps_ns, theta_ns, omega_ns_s, sd_theta_ns, sd_omega_ns_s, cov,
                    n_clocks, flags, ref, period_ns, grid_phase_ns, steps, last_step_gps_ns, now_gps_ns, source=SIGCORR_NET,
                    version=3):
    """period_ns: a fractions.Fraction (or int) -- the mark's exact period in ns.  theta_ns: int, float or Fraction.
    Version 3 (default) carries theta of any size as whole seconds + nanoseconds; version 2 keeps the double and its guard.
    Raises on a value that would not survive the wire exactly (NaN/inf theta; |theta| >= 2**53 ns at version 2; a period
    whose numerator or denominator does not fit)."""
    from fractions import Fraction
    p = Fraction(period_ns)
    if isinstance(theta_ns, float) and not math.isfinite(theta_ns):
        raise ValueError(f"theta {theta_ns!r} ns is not finite")
    if version == 2 and abs(theta_ns) >= THETA_MAX_NS:
        raise ValueError(f"theta {theta_ns!r} ns cannot be carried to 1 ns in a double")
    if p <= 0 or p.numerator >= 2 ** 64 or p.denominator >= 2 ** 32:
        raise ValueError(f"period {p} ns does not fit uint64/uint32")
    if not 0 <= grid_phase_ns < p:
        raise ValueError(f"grid phase {grid_phase_ns} ns is not in [0, period)")
    tail = (float(omega_ns_s), float(sd_theta_ns), float(sd_omega_ns_s), float(cov), n_clocks, flags, ref.encode()[:8],
            p.numerator, p.denominator, float(grid_phase_ns), min(int(steps), 65535), int(last_step_gps_ns or 0), int(now_gps_ns))
    head = (source, sig_id.encode()[:16], int(freq_hz), observable, int(epoch_gps_ns))
    if version == 2:
        body = struct.pack(SIGCORR2_FMT, *head, float(theta_ns), *tail)
    elif version == 3:
        ts, tfrac = split_theta_ns(theta_ns)
        if not -2 ** 63 <= ts < 2 ** 63: raise ValueError(f"theta {theta_ns!r} ns: whole seconds do not fit int64")
        body = struct.pack(SIGCORR3_FMT, *head, ts, float(tfrac), *tail)
    else:
        raise ValueError(f"SIGCORR version {version} is not one this encoder writes {SIGCORR_VERSIONS}")
    return frame(payload(SUB_SIGCORR, version, body))


def sigcorr_version(p):
    """-> the SIGCORR sub-type version of a 1313 payload, or None if it is not a SIGCORR payload at all."""
    return p[3] if msg_number(p) == MSG and p[2] == SUB_SIGCORR else None


def sigcorr2_decode(p):
    """-> dict, or None if not a SIGCORR version-2 or version-3 payload.  age_s comes from the message's own two stamps.
    theta_ns is a float for version 2 and an EXACT Fraction for version 3 (also given as theta_s + theta_frac_ns)."""
    from fractions import Fraction
    if msg_number(p) != MSG or p[2] != SUB_SIGCORR or p[3] not in SIGCORR_VERSIONS: return None
    ver = p[3]
    if ver == 2:
        (src, sid, fhz, obs, ep, th, om, sdt, sdo, cv, n, fl, ref, pn, pd, gph, st, lst, now) = \
            struct.unpack(SIGCORR2_FMT, p[4:4 + struct.calcsize(SIGCORR2_FMT)]); ts = tfrac = None
    else:
        (src, sid, fhz, obs, ep, ts, tfrac, om, sdt, sdo, cv, n, fl, ref, pn, pd, gph, st, lst, now) = \
            struct.unpack(SIGCORR3_FMT, p[4:4 + struct.calcsize(SIGCORR3_FMT)])
        th = Fraction(ts) * NS_PER_S + Fraction(tfrac)       # exact: the double's value, not a rounding of it
    return {"kind": "SigNetCorr" if src == SIGCORR_NET else "SigLocalCorr", "version": ver, "sigclock": sid.rstrip(b"\0").decode(),
            "theta_s": ts, "theta_frac_ns": tfrac,
            "freq_hz": fhz, "observable": OBSERVABLES.get(obs, str(obs)), "observable_code": obs, "epoch_gps_ns": ep,
            "theta_ns": th, "omega_ns_s": om, "sd_theta_ns": sdt, "sd_omega_ns_s": sdo, "cov": cv, "n_clocks": n,
            "geometry_removed": bool(fl & FLAG_GEOMETRY_REMOVED), "ref_relative": bool(fl & FLAG_REF_RELATIVE),
            "step_pending": bool(fl & FLAG_STEP_PENDING), "unlocked": bool(fl & FLAG_UNLOCKED),
            "label_free": bool(fl & FLAG_LABEL_FREE), "flags": fl, "ref": ref.rstrip(b"\0").decode(),
            "period_ns": Fraction(pn, pd), "grid_phase_ns": gph, "steps": st, "last_step_gps_ns": lst or None,
            "bbgnd_now_gps_ns": now, "age_s": (now - ep) / 1e9}


# ------------------------------------------------------------------ OBS version 2: a MARK observation (2026-12-18)
# One producer's observation of one mark-on-grid SigClock (docs/design/bbgld-cold-start-from-hd-radio.md, "Interfaces"):
# the mark's time on the producer's GNSS-locked PHC and its decoded label, with the watermark solution's verdict and ids, the
# producer's provenance key and its systematic sds.  bbgnd_marks consumes the decoded dict as is.
#   * mark_gps_ns is a RAW ARRIVAL at a producer, which locates its site: it travels ONLY on that clock's "<clock>-OBS" upload
#     mount, readable by bbgnd alone (bbgnd_caster).  Never put a MARK frame on a public mount.
#   * the label is EXACT: an integer ns plus num/den (HD's frame is 65536/44100 s, so labels are not whole ns); den 0 = none.
#   * a verdict code of 0 means NO VERDICT STATED, which bbgnd refuses (it is never read as "no drop").
#   * a systematic sd of NaN means not stated; none stated at all is refused downstream.
#   * core_version: the decoder's code version with the nrsc5 patch hash folded in.  The mark's CONVENTION lives in that
#     code (block window and phase-slope sign, CP offset, RF12's symbol-0 rule), so it is part of the provenance key
#     (Survey, 2026-12-18): a decoder change is a new segment, never a step on every station at once.
#   * sd_ns is the mark's RANDOM sd (edge scatter, or from the fold's N via the gain law); systematic terms go separately.
#   * lock_frac is the HD lock bit's fraction over the capture; an HD observation without it is UNLOCKED at bbgnd.
#   * site_const_version: None and 0 are one value on the wire, so versions start at 1 and bbgnd refuses 0 as unstated.
#   * receiver_serial (12 B) is the serial AFTER the driver prefix ("2E9C7DD7" from "airspy-2E9C7DD7"), on both sides
#     (Caleb's worker and Survey's arm send it so; bbgnd keys the provenance on the string as sent).
#   * Selftest fixtures use FICTITIOUS station frequencies (HD-TEST at 100.1 MHz): a fixture naming a real frequency beside
#     a producer host reads as "which site receives which emitter", a withheld class in this public repository.
MARK_FMT = ">16s16sBIqqqIIfB24s24s8s12s12s12s12s16sHfffffff"
VERDICTS = {0: None, 1: "PASS", 2: "FAIL:drop", 3: "FAIL:carry", 4: "FAIL:comb", 5: "FAIL:pps", 255: "FAIL:other"}
_VERDICT_CODE = {v: k for k, v in VERDICTS.items()}
SYS_SD = ("band_delay", "pre_injection", "chain")


def _s(b):
    v = b.rstrip(b"\0").decode()
    return v or None


def mark_encode(o):
    """o: the dict bbgnd_marks.SigClockMarks.observe() takes (plus 'sigclock', 'observable', 'freq_hz').  Raises rather than
    round anything that must arrive exact."""
    from fractions import Fraction
    lab = o.get("label_gps_ns")
    if lab is None:
        li, rn, rd = 0, 0, 0
    else:
        F = Fraction(lab); li = F.numerator // F.denominator; rem = F - li
        rn, rd = rem.numerator, rem.denominator
        if rd >= 2 ** 32: raise ValueError(f"label {F} ns: remainder denominator {rd} does not fit uint32")
    v = o.get("wms_verdict")
    if v not in _VERDICT_CODE: v = "FAIL:other"
    nan = float("nan")
    sysd = o.get("systematic_sd_ns") or {}
    unknown = set(sysd) - set(SYS_SD)
    if unknown: raise ValueError(f"systematic sd components {sorted(unknown)} have no field on the wire")
    def b(k, n):                     # a string too long for its field is REFUSED: a truncated id can collide (dedup keys)
        x = ("" if o.get(k) is None else str(o[k])).encode()
        if len(x) > n: raise ValueError(f"{k} {o[k]!r} is longer than its {n}-byte field")
        return x
    body = struct.pack(MARK_FMT, b("producer", 16), b("sigclock", 16), int(o["observable"]), int(o.get("freq_hz") or 0),
                       int(o["t_gps_ns"]), int(o["mark_gps_ns"]), li, rn, rd, float(o["sd_ns"]), _VERDICT_CODE[v],
                       b("wms_id", 24), b("capture_id", 24), b("chain", 8), b("receiver_serial", 12),
                       b("band_delay_source", 12), b("band_delay_cal_id", 12), b("retune_cal_id", 12),
                       b("core_version", 16), int(o.get("site_const_version") or 0),
                       *[float(sysd.get(k, nan)) for k in SYS_SD],
                       *[nan if o.get(k) is None else float(o[k])
                         for k in ("lock_frac", "frame_rate_ppb", "frame_rate_sd_ppb", "wm_rate_sd_ppb")])
    return frame(payload(SUB_OBS, 2, body))


def mark_decode(p):
    """-> the observation dict bbgnd_marks consumes, or None if not an OBS version-2 payload."""
    from fractions import Fraction
    if msg_number(p) != MSG or p[2] != SUB_OBS or p[3] != 2: return None
    (prod, sid, obs, fhz, t, mark, li, rn, rd, sd, vc, wid, cid, ch, rs, bds, bdc, rtc, core, scv,
     *fl) = struct.unpack(MARK_FMT, p[4:4 + struct.calcsize(MARK_FMT)])
    sysv, (lf, fr, frs, wms) = fl[:3], fl[3:]
    fin = lambda x: None if x != x else x
    return {"producer": _s(prod), "sigclock": _s(sid), "observable": obs, "freq_hz": fhz, "t_gps_ns": t, "mark_gps_ns": mark,
            "label_gps_ns": None if rd == 0 else li + Fraction(rn, rd), "sd_ns": sd,
            "wms_verdict": VERDICTS.get(vc, "FAIL:other"), "wms_id": _s(wid), "capture_id": _s(cid), "chain": _s(ch),
            "receiver_serial": _s(rs), "band_delay_source": _s(bds), "band_delay_cal_id": _s(bdc), "retune_cal_id": _s(rtc),
            "core_version": _s(core), "site_const_version": scv, "systematic_sd_ns": {k: x for k, x in zip(SYS_SD, sysv) if x == x},
            "lock_frac": fin(lf), "frame_rate_ppb": fin(fr), "frame_rate_sd_ppb": fin(frs), "wm_rate_sd_ppb": fin(wms)}


def mark_to_json(o):
    """A mark observation as ONE JSON line, exact: the label as 'num/den'.  The form a producing arm appends to its marks
    log, bbgad@exchange pushes, and bbgnd caches."""
    from fractions import Fraction
    d = dict(o)
    if d.get("label_gps_ns") is not None: d["label_gps_ns"] = str(Fraction(d["label_gps_ns"]))
    return json.dumps(d, sort_keys=True, allow_nan=False, default=str)


def mark_from_json(line):
    from fractions import Fraction
    d = json.loads(line)
    if d.get("label_gps_ns") is not None: d["label_gps_ns"] = Fraction(d["label_gps_ns"])
    return d


def _selftest():
    # CRC-24Q known answer: RTCM 1005-style reference vector is not at hand; use the defining property instead --
    # a frame's CRC over (header+payload+crc) residue is zero, and a single flipped bit is always caught.
    f = hb_encode("MadHat", 1_000_000_000_123, "STEADY", "abc1234", 0.4, 6.3, 7)    # an OLD name, encoded as LOCKED
    ps, used = parse_frames(b"junk" + f + f)
    assert len(ps) == 2 and used == 4 + 2 * len(f), (len(ps), used)
    # a false preamble with a plausible length WAITS for more bytes (correct for a live stream), then resyncs on the CRC
    ps2, used2 = parse_frames(b"\xd3\x00" + f)
    assert ps2 == [] and used2 == 0
    ps3, _ = parse_frames(b"\xd3\x00" + f + bytes(300) + f)
    assert len(ps3) >= 1
    hb = hb_decode(ps[0]); assert hb["reporter"] == "MadHat" and hb["mode"] == "LOCKED" and hb["code"] == "abc1234" and hb["arms"] == 7
    assert msg_number(ps[0]) == 1313
    for bit in range(0, len(f) * 8, 37):
        g = bytearray(f); g[bit // 8] ^= 1 << (bit % 8)
        if bit // 8 == 0: continue                                    # flipping the preamble just hides the frame
        assert parse_frames(bytes(g))[0] == [], f"CRC missed a flip at bit {bit}"
    row = {"host": "NewHat", "slot240": "7463600", "t_session_start": "1791264000.25", "channel": "24", "detected": "1", "epoch_ok": "1",
           "retunes_before": "2", "y_ns": "8273.178", "sigma_ns": "20.0", "peak": "475.97", "control": "18.1", "hw_ns": "244.1",
           "tauA_ns": "11232.35", "eps_ppb": "-565.136", "eps_b_ppb": "", "closure_ns": "-3878.0", "gain_db": "15.7",
           "adc_peak": "0.3333", "station_rate_ppb": "-83.41", "z_ns": "", "sA": "745472", "sU": "5595136", "fields": "81",
           "rate_fields": "79", "fc_hz": "530809440.6"}
    fo = obs_encode(row); po, _ = parse_frames(fo); d = obs_decode(po[0])
    assert d["host"] == "NewHat" and d["slot240"] == "7463600" and d["channel"] == "24" and d["epoch_ok"] == "1"
    assert abs(float(d["y_ns"]) - 8273.178) < 1e-3 and d["eps_b_ppb"] == "" and d["z_ns"] == "" and abs(float(d["fc_hz"]) - 530809440.6) < 1e-3
    assert abs(float(d["t_session_start"]) - 1791264000.25) < 1e-6 and d["sU"] == "5595136"
    assert hb_decode(po[0]) is None and obs_decode(ps[0]) is None             # each decoder refuses the other sub-type
    fs_ = sigcorr_encode("ATSC24-PN511", 24, 1, 1_475_000_000_000_000_000, 8273.125, 78.93, 61.0, 0.12, -0.5, 1, FLAG_REF_RELATIVE, "FoB1")
    pc, _ = parse_frames(fs_); sc = sigcorr_decode(pc[0])
    assert sc["kind"] == "SigNetCorr" and sc["sigclock"] == "ATSC24-PN511" and sc["channel"] == 24 and sc["observable"] == "PN511"
    assert abs(sc["theta_ns"] - 8273.125) < 1e-9 and sc["ref_relative"] and not sc["geometry_removed"] and sc["ref"] == "FoB1"
    assert obs_decode(pc[0]) is None and hb_decode(pc[0]) is None and sigcorr_decode(po[0]) is None
    # version 2: an HD frame clock whose B is hours plus seconds, carried to the ns; and the v1 decoder REFUSES it
    from fractions import Fraction
    TF = Fraction(65536 * 10 ** 9, 44100)                                        # HD's L1 frame, exactly, in ns
    B = 3 * 3600e9 + 17.25e9 + 123456.789                                         # hours + 15-19 s + an edge offset
    f2 = sigcorr2_encode("HD-TEST", 100_100_000, OBS_HD_FRAME, 1_480_000_000_000_000_000, B, 0.0, 800.0, 1e-3, 0.0, 2,
                         FLAG_REF_RELATIVE | FLAG_STEP_PENDING, "FoB0", TF, 0.0, 1, 1_479_999_000_000_000_000,
                         1_480_000_300_000_000_000, version=2)                   # the VERSION-2 round trip (v3 below)
    p2, _ = parse_frames(f2); s2 = sigcorr2_decode(p2[0]); assert s2["version"] == 2 and isinstance(s2["theta_ns"], float)
    assert s2["sigclock"] == "HD-TEST" and s2["freq_hz"] == 100_100_000 and s2["observable"] == "HD frame"
    assert s2["theta_ns"] == B and s2["period_ns"] == TF and s2["step_pending"] and not s2["unlocked"] and s2["steps"] == 1
    assert abs(s2["age_s"] - 300.0) < 1e-9 and s2["last_step_gps_ns"] == 1_479_999_000_000_000_000
    assert sigcorr_decode(p2[0]) is None and sigcorr2_decode(pc[0]) is None        # neither version's decoder takes the other
    P12 = Fraction(2218 * 10 ** 6, 9)                                            # an ATSC 3.0 frame period, 246.444... ms
    s3 = sigcorr2_decode(parse_frames(sigcorr2_encode("ATSC3-RF12-BOOT", 207_000_000, OBS_ATSC3_BOOT, 1, -2.5e9, 0, 15, 0, 0,
                                                      2, 0, "FoB0", P12, 1234.5, 0, 0, 2))[0][0])
    assert s3["period_ns"] == P12 and s3["grid_phase_ns"] == 1234.5 and s3["last_step_gps_ns"] is None
    # VERSION 3 (2026-12-19): theta as whole seconds + nanoseconds.  (a) a 27-year station bias (one HD exciter's) with a 1/4 ns
    # remainder round-trips EXACTLY; (b) a negative theta splits by floor and round-trips; (c) a small theta is unchanged in
    # value and the Fraction equals the float; (d) the same value at version 2 is refused by the guard; (e) v1 refuses v3 and
    # the v2/v3 decoder refuses v1; (f) a version-2 frame still decodes (the transition)
    B27 = Fraction(850_700_000_123_456_789) + Fraction(1, 4)
    f3 = sigcorr2_encode("hd:facE27", 105_000_000, OBS_HD_FRAME, 1_480_000_000_000_000_000, B27, -773.2, 29_400.0, 50.0, 0.0, 1,
                         FLAG_REF_RELATIVE, "FoB0", TF, 0.0, 1, 0, 1_480_000_300_000_000_000)
    p3, _ = parse_frames(f3); s3b = sigcorr2_decode(p3[0])
    assert s3b["version"] == 3 and isinstance(s3b["theta_ns"], Fraction) and s3b["theta_ns"] == B27, (s3b["theta_ns"], B27)
    assert s3b["theta_s"] == 850_700_000 and s3b["theta_frac_ns"] == 123_456_789.25 and s3b["period_ns"] == TF and s3b["omega_ns_s"] == -773.2
    sneg = sigcorr2_decode(parse_frames(sigcorr2_encode("x", 1, OBS_ATSC3_BOOT, 1, -2.5e9, 0, 1, 0, 0, 1, 0, "FoB0", P12, 0.0, 0, 0, 2))[0][0])
    assert sneg["theta_s"] == -3 and sneg["theta_frac_ns"] == 0.5e9 and sneg["theta_ns"] == Fraction(-2_500_000_000), sneg
    ssm = sigcorr2_decode(parse_frames(sigcorr2_encode("x", 1, OBS_HD_FRAME, 1, 123456.789, 0, 1, 0, 0, 1, 0, "FoB0", TF, 0.0, 0, 0, 2))[0][0])
    assert ssm["theta_ns"] == Fraction(123456.789) and float(ssm["theta_ns"]) == 123456.789, ssm["theta_ns"]
    try:
        sigcorr2_encode("x", 1, OBS_HD_FRAME, 1, float(B27), 0, 1, 0, 0, 1, 0, "FoB0", TF, 0.0, 0, 0, 2, version=2); refused = False
    except ValueError: refused = True
    assert refused, "version 2 must still refuse a theta a double cannot carry"
    assert sigcorr_decode(p3[0]) is None and sigcorr2_decode(pc[0]) is None and sigcorr_version(p3[0]) == 3 and sigcorr_version(p2[0]) == 2
    assert sigcorr_version(po[0]) is None
    assert sigcorr2_decode(p2[0])["version"] == 2 and sigcorr2_decode(p2[0])["theta_ns"] == B      # v2 frames still decode
    try:
        sigcorr2_encode("x", 1, OBS_HD_FRAME, 1, float("nan"), 0, 1, 0, 0, 1, 0, "FoB0", TF, 0.0, 0, 0, 2); refused = False
    except ValueError: refused = True
    assert refused, "a NaN theta must be refused at version 3"
    print("SIGCORR v3 OK: a 27-year theta with a 1/4 ns remainder round-trips exactly as whole seconds + ns; v2 still decodes and still refuses it", flush=True)
    for bad in (dict(theta=float("nan")), dict(theta=2.0 ** 53, version=2), dict(period=Fraction(1, 2 ** 33)), dict(phase=float(P12))):
        try:
            sigcorr2_encode("X", 1, 4, 0, bad.get("theta", 0.0), 0, 0, 0, 0, 0, 0, "", bad.get("period", P12),
                            bad.get("phase", 0.0), 0, 0, 0, version=bad.get("version", 3))
        except ValueError:
            continue
        raise AssertionError(f"sigcorr2_encode accepted {bad}")
    assert sigcorr2_decode(parse_frames(sigcorr2_encode("X", 1, 4, 0, 2.0 ** 53, 0, 0, 0, 0, 0, 0, "", P12, 0.0, 0, 0, 0))[0][0])["theta_ns"] == 2 ** 53
    # --- OBS v2, a MARK observation: exact label, verdict, ids, provenance key, systematic sds; refusals
    om = {"producer": "MadHat", "sigclock": "HD-TEST", "observable": OBS_HD_FRAME, "freq_hz": 100_100_000,
          "t_gps_ns": 1_480_000_000_123_456_789, "mark_gps_ns": 1_480_000_017_250_123_456,
          "label_gps_ns": 995_910_647 * TF, "sd_ns": 210.5, "wms_verdict": "PASS", "wms_id": "wms-20261218-0001",
          "capture_id": "cap-0001", "chain": "airspy6", "receiver_serial": "2E9C7DD7", "band_delay_source": "comb_at_X",
          "band_delay_cal_id": "cal-207-1", "retune_cal_id": None, "core_version": "a1b2c3d+nr9f8e", "site_const_version": 3,
          "systematic_sd_ns": {"band_delay": 30.0, "pre_injection": 5.0}, "lock_frac": 1.0, "frame_rate_ppb": 0.25,
          "frame_rate_sd_ppb": 0.5, "wm_rate_sd_ppb": 0.3}
    fm = mark_encode(om); dm = mark_decode(parse_frames(fm)[0][0])
    assert dm["label_gps_ns"] == om["label_gps_ns"] and isinstance(dm["label_gps_ns"], Fraction)    # exact, not a float
    for k in ("producer", "sigclock", "observable", "freq_hz", "t_gps_ns", "mark_gps_ns", "wms_verdict", "wms_id", "capture_id",
              "chain", "receiver_serial", "band_delay_source", "band_delay_cal_id", "core_version", "site_const_version",
              "systematic_sd_ns"):
        assert dm[k] == om[k], (k, dm[k], om[k])
    for k in ("lock_frac", "frame_rate_ppb", "frame_rate_sd_ppb", "wm_rate_sd_ppb"):     # float32 on the wire
        assert abs(dm[k] - om[k]) <= 1e-6 * max(1.0, abs(om[k])), (k, dm[k], om[k])
    assert dm["retune_cal_id"] is None and abs(dm["sd_ns"] - 210.5) < 1e-3
    assert obs_decode(parse_frames(fm)[0][0]) is None and mark_decode(parse_frames(fo)[0][0]) is None   # v1 and v2 apart
    # a MISSING verdict stays missing on the wire (never becomes PASS), an absent label stays absent, NaN rates stay None,
    # an RF12 label (den 9) round-trips
    om2 = dict(om, wms_verdict=None, label_gps_ns=None, frame_rate_ppb=None, lock_frac=None, systematic_sd_ns={})
    dm2 = mark_decode(parse_frames(mark_encode(om2))[0][0])
    assert dm2["wms_verdict"] is None and dm2["label_gps_ns"] is None and dm2["frame_rate_ppb"] is None
    assert dm2["lock_frac"] is None and dm2["systematic_sd_ns"] == {}
    lab12 = Fraction(100_300_0000, 9) + 6_005_410_282 * P12
    assert mark_decode(parse_frames(mark_encode(dict(om, label_gps_ns=lab12)))[0][0])["label_gps_ns"] == lab12
    for bad in (dict(systematic_sd_ns={"band": 1.0}), dict(label_gps_ns=Fraction(1, 2 ** 33)),
                dict(wms_id="w" * 25), dict(sigclock="S" * 17)):
        try:
            mark_encode(dict(om, **bad))
        except ValueError:
            continue
        raise AssertionError(f"mark_encode accepted {bad}")
    print(f"selftest OK -- 1313/OBS v2 MARK ({len(fm)} B) carries an exact label (HD 1/441 ns, RF12 1/9 ns), the verdict "
          "(a missing one stays missing), ids, provenance and systematic sds, and refuses what it cannot carry (an id too long "
          "is refused, never truncated); ", end="")
    print(f"selftest OK -- 1313/SIGCORR v2 ({len(f2)} B) carries B of hours to the ns, an exact period, its flags and age, "
          "and refuses what it cannot carry; ", end="")
    print(f"selftest OK -- 1313/SIGCORR ({len(fs_)} B) round-trips as a SigNetCorr; ", end="")
    print(f"selftest OK -- 1313/HB ({len(f)} B) and 1313/OBS ({len(fo)} B) round-trip, missing values survive as empty, "
          "decoders refuse each other's sub-type, garbage skipped, every tested single-bit flip rejected")


if __name__ == "__main__":
    _selftest()
