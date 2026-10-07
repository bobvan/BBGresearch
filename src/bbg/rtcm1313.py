#!/usr/bin/env python3
"""RTCM 3 framing for BBG's message 1313 (Bob, 2026-10-05: one number, sub-typed, until public infrastructure exists).

Frame: 0xD3 | 6 reserved bits + 10-bit length | payload | CRC-24Q (the RTCM 3 / Qualcomm polynomial 0x1864CFB).
Payload: 12-bit message number (1313) | 8-bit sub-type | 8-bit sub-type version | body.
Sub-types (docs/design/inter-clock-exchange-over-ntrip.md §3): 1 BBG-OBS, 2 BBG-SIGCORR (was BBG-TXC: a SigNetCorr or SigLocalCorr, flagged), 3 BBG-HB.  All three are defined.
Bodies are fixed-layout big-endian (struct), version-tagged, parsed by us -- pyrtcm returns type + raw payload, which is
all we rely on (PePPAR-Fix's production pattern).  Positions are never encoded (a NEVER row).
"""
import struct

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
    print(f"selftest OK -- 1313/SIGCORR ({len(fs_)} B) round-trips as a SigNetCorr; ", end="")
    print(f"selftest OK -- 1313/HB ({len(f)} B) and 1313/OBS ({len(fo)} B) round-trip, missing values survive as empty, "
          "decoders refuse each other's sub-type, garbage skipped, every tested single-bit flip rejected")


if __name__ == "__main__":
    _selftest()
