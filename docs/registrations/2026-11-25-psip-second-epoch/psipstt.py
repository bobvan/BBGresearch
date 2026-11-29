#!/usr/bin/env python3
"""ATSC PSIP System Time Table (STT) decoder with packet ARRIVAL times, built on atsc_tsid.py's 8-VSB chain.

Purpose (survey): how far each ATSC 1.0 station's broadcast time is from UTC.  A/65: system_time is a count of GPS
seconds since 1980-01-06T00:00:00Z, GPS_UTC_offset the leap seconds between; "accurate and correct to within +-1 second
... as timed at the arrival in the decoder of the Transport Stream packet containing the last byte of the
system_time field".  We report, per STT section,  e = (UTC that the STT states) - (arrival time of that packet).
system_time is an INTEGER second, so a single e only bounds the station's offset to a 1 s window; across many STTs at
different sub-second phases, min(e) and max(e) bound it from both sides.

Arrival time: the packet's 207 RS-coded bytes are spread over 52 segments by the convolutional interleaver, so the packet
is complete when its LAST-transmitted byte arrives.  We map that byte to its data segment and symbol, then to a capture
sample through the field-sync positions atsc_tsid.demod measures, then to UTC through the capture's t0 (UTC of sample 0).
Resolution ~one segment (77 us); the absolute accuracy is the t0's.
SELFTEST SCOPE, stated so it is not over-read: the truth arrival time in the selftest is computed with this file's OWN
byte-to-symbol mapping (last_byte_position, r_index_to_symbol), so its +0.0 us agreement validates the field-sync ->
sample -> UTC timing only, NOT the byte placement.  That placement ignores the 12-encoder intrasegment interleave, an
error bounded by construction at one data segment (77 us), which is irrelevant against the +-1 s specification.

usage:
  psipstt.py --selftest
  psipstt.py FILE --fs HZ --fc HZ --ch N --t0 UNIX [--fmt ci16|cf32|cu8] [--max-s S] [--json]
"""
import sys, os, json, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atsc_tsid as A

GPS_EPOCH_UNIX = 315964800
FIELD_BYTES = 312 * 207


def last_byte_position(block):
    """For RS block `block` (output order), the R-stream index of its last-transmitted byte."""
    m = np.arange(block * 207, block * 207 + 207)
    return int(np.max(m + 208 * (m % 52)))


def r_index_to_symbol(n):
    """R-stream byte index -> (field index, symbol index within the field), to segment precision plus byte position."""
    f, r = divmod(n, FIELD_BYTES)
    seg, b = divmod(r, 207)
    return f, (1 + seg) * A.SEG + 4 + 4 * b                      # 4 symbols per byte, after the 4-symbol segment sync


def stt_sections(packets):
    """Reassemble PID 0x1FFB sections; yield STT dicts with the index of the packet in which each section COMPLETES."""
    out = []; buf = None; start_i = None
    for i, (f, s, ok, p) in enumerate(packets):
        if not ok:
            buf = None; continue
        pid = ((p[1] & 0x1F) << 8) | p[2]
        if pid != 0x1FFB: continue
        afc = (p[3] >> 4) & 3; pay = p[4:]
        if afc == 3: pay = pay[1 + pay[0]:]
        elif afc != 1: continue
        if p[1] & 0x40:
            ptr = pay[0]
            if buf is not None and ptr: buf += pay[1:1 + ptr]; out += _take(buf, i)
            buf = bytearray(pay[1 + ptr:])
        elif buf is not None: buf += pay
        if buf is not None: out += _take(buf, i)
    return out


def _take(b, i):
    got = []
    while len(b) >= 3 and b[0] != 0xFF:
        L = ((b[1] & 0x0F) << 8) | b[2]
        if len(b) < 3 + L: break
        sec = bytes(b[:3 + L]); del b[:3 + L]
        if sec[0] != 0xCD or len(sec) < 17: continue
        crc_ok = A.crc32_mpeg(sec[:-4]) == int.from_bytes(sec[-4:], "big")
        st = int.from_bytes(sec[9:13], "big"); off = sec[13]; ds = int.from_bytes(sec[14:16], "big")
        got.append(dict(packet=i, crc_ok=crc_ok, protocol_version=sec[8], system_time=st, gps_utc_offset=off,
                        daylight_saving=f"{ds:04X}", utc_unix=GPS_EPOCH_UNIX + st - off))
    return got


def decode(x, fs, fc, ch, t0, log=print):
    fpn = A.channel_edge(ch) + A.PILOT_OFFSET - fc
    fields, diag = A.demod(x, fs, fpn, log)
    if len(fields) < 3: return diag, []
    starts = np.array(diag["field_starts"], float)               # in fs2 samples
    from fractions import Fraction
    r = Fraction(2 * A.SR / fs).limit_denominator(4000); fs2 = fs * r.numerator / r.denominator
    eqs = [A.equalise(s)[0] for s in fields]
    R = A.fields_to_bytes(eqs)
    pk, st = A.bytes_to_packets(R, len(eqs)); diag["rs"] = st
    out = []
    for s in stt_sections(pk):
        n = last_byte_position(s["packet"])
        fi, sym = r_index_to_symbol(n)
        if fi + 1 >= len(starts): continue
        T = (starts[fi + 1] - starts[fi]) / (A.SEG * A.NSEG)
        samp = starts[fi] + sym * T
        s["arrival_unix"] = t0 + samp / fs2
        s["error_s"] = s["utc_unix"] - s["arrival_unix"]
        out.append(s)
    return diag, out


# ---------------------------------------------------------------- selftest: the atsc_tsid simulator with STTs inserted
def _tx_bytes_with_stt(nfields, tsid, chans, seed=0, stt_every=300, stt_fn=None):
    rng = np.random.default_rng(seed)
    pat, tvct = A.make_pat(tsid), A.make_tvct(tsid, chans)
    pkts, cc = [], {}
    for f in range(nfields):
        for s in range(312):
            blk = f * 312 + s
            if s % 50 == 0: pid, sec = 0x0000, pat
            elif blk % stt_every == 7: pid, sec = 0x1FFB, stt_fn(blk)
            elif s % 50 == 25: pid, sec = 0x1FFB, tvct
            else: pid, sec = 0x1FFF, None
            c = cc.get(pid, 0); cc[pid] = c + 1
            if sec is None: pkts.append(A.ts_packet(pid, bytes(rng.integers(0, 256, 184, dtype=np.uint8)), cc=c))
            else: pkts.append(A.ts_packet(pid, b"\x00" + sec, pusi=True, cc=c))
    data = np.frombuffer(b"".join(p[1:] for p in pkts), np.uint8).reshape(nfields, 312 * 187)
    data = data ^ A.randomizer_keystream()[None, :]
    rs = np.frombuffer(b"".join(A.rs_encode(data[f, s * 187:(s + 1) * 187]) for f in range(nfields) for s in range(312)), np.uint8)
    return A.interleave(rs, seed=seed + 99)[:nfields * 312 * 207]


def make_stt(system_time, off=18):
    body = bytes([0]) + system_time.to_bytes(4, "big") + bytes([off]) + (0x6000).to_bytes(2, "big")
    L = 5 + len(body) + 4
    s = bytes([0xCD, 0xF0 | (L >> 8), L & 0xFF, 0, 0, 0xC1, 0, 0]) + body
    return s + A.crc32_mpeg(s).to_bytes(4, "big")


def selftest():
    fs = 8e6; nf = 8
    t0 = 1793500000.25                                           # UTC of capture sample 0
    sps_tx = 4; hdelay = None
    truth = {}
    def t_of_block(blk):                                         # truth arrival time of a block's last byte
        n = last_byte_position(blk); fi, sym = r_index_to_symbol(n)
        return fi * A.NSEG * A.SEG + sym                         # symbol index from the first field sync
    for err in (+0.4, -0.6):
        def stt_fn(blk, err=err):
            # station states floor(arrival + err) as UTC, in GPS seconds
            t_arr = t0 + t_of_block(blk) / A.SR
            truth[blk] = t_arr
            return make_stt(int(np.floor(t_arr + err)) - GPS_EPOCH_UNIX + 18)
        orig = A.tx_bytes
        A.tx_bytes = lambda n, ts, ch, seed=0: _tx_bytes_with_stt(n, ts, ch, seed, stt_fn=stt_fn)
        try:
            sym = A.tx_symbols(nf, 0x2373, [("TEST", 48, 1, 0x2373, 1)])
        finally:
            A.tx_bytes = orig
        pil = A.PILOT_OFFSET - 3e6
        x = A.tx_iq(sym, fs, pil, 0.0, 30)
        # tx_iq's full convolution delays the waveform by half the filter; sample 0 of x is then t0 - that delay
        hl = len(A.vsb_filter(sps_tx * A.SR)) // 2
        t0_x = t0 - hl / (sps_tx * A.SR)
        diag, stts = decode(x, fs, A.channel_edge(14) + A.PILOT_OFFSET - pil, 14, t0_x, log=lambda *a: None)
        print(f"  injected floor(arrival {err:+.1f} s): fields {diag['fields_found']}, RS {diag.get('rs')}, STT {len(stts)}")
        assert len(stts) >= 3, stts
        for s in stts:
            assert s["crc_ok"] and s["gps_utc_offset"] == 18
            tr = truth[s["packet"] + 312 * 0] if s["packet"] in truth else None
            # the decoder's packet index counts from the first decoded field; the simulator's block 0 is the first field
            dt = s["arrival_unix"] - truth.get(s["packet"], np.nan)
            print(f"    packet {s['packet']:5d}  e {s['error_s']:+.4f} s  arrival-vs-truth {dt*1e6:+8.1f} us")
            assert abs(dt) < 200e-6, dt                          # ~2 segments
            assert -1.0 < s["error_s"] - err <= 0.0 + 1e-6
    print("selftest OK -- STT sections decoded with CRC, GPS-UTC offset, and arrival time to < 200 us")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?"); ap.add_argument("--fs", type=float); ap.add_argument("--fc", type=float)
    ap.add_argument("--ch", type=int); ap.add_argument("--t0", type=float, help="UTC (unix s) of the capture's sample 0")
    ap.add_argument("--fmt", default="ci16"); ap.add_argument("--max-s", type=float, default=2.0)
    ap.add_argument("--selftest", action="store_true"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.selftest or not a.file: return selftest()
    x = A.load(a.file, a.fmt)[:int(a.fs * a.max_s)]; x = x - np.mean(x)
    diag, stts = decode(x, a.fs, a.fc, a.ch, a.t0)
    res = {"file": a.file, "ch": a.ch, "t0": a.t0, "fields": diag.get("fields_found"), "rs": diag.get("rs"), "stt": stts}
    print(json.dumps(res, indent=1, default=str) if a.json else
          "\n".join(f"ch{a.ch} STT crc {s['crc_ok']} off {s['gps_utc_offset']} e {s.get('error_s', float('nan')):+.3f} s" for s in stts) or f"ch{a.ch}: no STT ({diag.get('rs')})")


if __name__ == "__main__":
    main()
