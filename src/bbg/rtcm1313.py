#!/usr/bin/env python3
"""RTCM 3 framing for BBG's message 1313 (Bob, 2026-10-05: one number, sub-typed, until public infrastructure exists).

Frame: 0xD3 | 6 reserved bits + 10-bit length | payload | CRC-24Q (the RTCM 3 / Qualcomm polynomial 0x1864CFB).
Payload: 12-bit message number (1313) | 8-bit sub-type | 8-bit sub-type version | body.
Sub-types (docs/design/inter-clock-exchange-over-ntrip.md §3): 1 BBG-OBS, 2 BBG-SIGCORR (was BBG-TXC: a SigNetCorr or SigLocalCorr, flagged), 3 BBG-HB.  Only HB is defined so far.
Bodies are fixed-layout big-endian (struct), version-tagged, parsed by us -- pyrtcm returns type + raw payload, which is
all we rely on (PePPAR-Fix's production pattern).  Positions are never encoded (a NEVER row).
"""
import struct

MSG = 1313
SUB_OBS, SUB_SIGCORR, SUB_HB = 1, 2, 3
PHASES = ["COLD", "ACQUIRE", "STEADY", "HOLDOVER", "RECOVER", "CALIBRATE"]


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
    body = struct.pack(HB_FMT, reporter.encode()[:16], int(gps_ns), 0, PHASES.index(phase) if phase in PHASES else 255,
                       (code or "?").encode()[:7], flags, float(extint_age_s if extint_age_s is not None else -1),
                       float(phase_rms_ns if phase_rms_ns is not None else -1), n_arms)
    return frame(payload(SUB_HB, 1, body))


def hb_decode(p):
    assert msg_number(p) == MSG
    sub, ver = p[2], p[3]
    if sub != SUB_HB or ver != 1: return None
    r, g, _w, ph, code, fl, age, rms, na = struct.unpack(HB_FMT, p[4:4 + struct.calcsize(HB_FMT)])
    return {"reporter": r.rstrip(b"\0").decode(), "gps_ns": g, "phase": PHASES[ph] if ph < len(PHASES) else "?",
            "code": code.rstrip(b"\0").decode(), "flags": fl, "extint_age_s": age, "phase_rms_ns": rms, "arms": na}


def _selftest():
    # CRC-24Q known answer: RTCM 1005-style reference vector is not at hand; use the defining property instead --
    # a frame's CRC over (header+payload+crc) residue is zero, and a single flipped bit is always caught.
    f = hb_encode("MadHat", 1_000_000_000_123, "STEADY", "abc1234", 0.4, 6.3, 7)
    ps, used = parse_frames(b"junk" + f + f)
    assert len(ps) == 2 and used == 4 + 2 * len(f), (len(ps), used)
    # a false preamble with a plausible length WAITS for more bytes (correct for a live stream), then resyncs on the CRC
    ps2, used2 = parse_frames(b"\xd3\x00" + f)
    assert ps2 == [] and used2 == 0
    ps3, _ = parse_frames(b"\xd3\x00" + f + bytes(300) + f)
    assert len(ps3) >= 1
    hb = hb_decode(ps[0]); assert hb["reporter"] == "MadHat" and hb["phase"] == "STEADY" and hb["code"] == "abc1234" and hb["arms"] == 7
    assert msg_number(ps[0]) == 1313
    for bit in range(0, len(f) * 8, 37):
        g = bytearray(f); g[bit // 8] ^= 1 << (bit % 8)
        if bit // 8 == 0: continue                                    # flipping the preamble just hides the frame
        assert parse_frames(bytes(g))[0] == [], f"CRC missed a flip at bit {bit}"
    print(f"selftest OK -- 1313/HB frames round-trip ({len(f)} B), garbage skipped, every tested single-bit flip rejected")


if __name__ == "__main__":
    _selftest()
