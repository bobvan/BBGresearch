#!/usr/bin/env python3
"""bbgad@watermark -- RULE 1 running continuously: prove the watermark FROM THE RF on every capture bbgld takes for it,
and report per radio/tune to bbgld as HEALTH, against an EXPECTATION per leg and band (R5: "not injected here" is not
"lost").  A loss is DETECTED and shown red, never repaired: no pin is ever touched here (RULE 2's prohibition on periodic
re-arming).

Why it exists, in one incident: on 2026-10-04 MadHat's ts2phc reported s2 for six hours while timestamping comb edges, and
the pin dump read armed throughout; on 2026-10-05 TimeHat's i226 reset 12 times on USB plug events, each reset silently
un-arming the PEROUTs while sysfs still printed them armed.  Only the RF tells the truth, and only continuously does it
tell it in time.

Detectors are require_signals' (comb_grid_db: notched, median fold, on/mid; pps_parity_db: odd/even of the 1 Hz family,
needs >= 5 s).  Expectations file (JSON, re-read on change):
  {"rtl-BBG3": {"162.55": {"comb": true, "pps": "unresolvable"}, "300": {"comb": true, "pps": "unresolvable"}}}
  comb/pps: true = must be present (absence is FAIL), false = must be absent, "unresolvable" = reported, never judged.

    bbgad_watermark.py --sock /run/bbgld/bbgad.sock --expect /etc/bbg/watermark-expect.json
    bbgad_watermark.py --selftest
"""
import argparse, json, os, socket, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, "..", "..", "tools"))
sys.path.insert(0, HERE); sys.path.append(TOOLS)      # TRANSITIONAL: require_signals lives in tools/ (see bbgld.py)
VERSION = "2026-11-07-expired"


EXPIRED_WINDOW_S = 3600.0


def expired_health(store, arm, path, now=None, ram_ttl_hint="RAM TTL"):
    """A capture's RAW was gone before this arm decoded it -- the RAM spool's TTL (2026-11-07) is too short for the arm's lag,
    e.g. under a disk stall.  Turn it into a NAMED alarm (Caleb): health spool:expired with the count in the last hour,
    rather than a fault line and a missing observation.  One key PER ARM, so two arms expiring in the same hour do not
    overwrite each other (Caleb).  Only ever FAIL: it clears by going STALE at max_age_s."""
    now = time.time() if now is None else now
    store.append(now); store[:] = [t for t in store if now - t < EXPIRED_WINDOW_S]
    return {"health": {"key": f"spool:expired:{arm}", "ok": False, "max_age_s": 3600, "t": now,
                       "summary": f"{arm}: raw gone before decode, {len(store)} in the last hour ({ram_ttl_hint} too short "
                                  f"for this arm's lag?); latest {os.path.basename(str(path))}"}}

COMB_HZ = 32000.0


def from_u8(u):
    a = u.astype(np.float32)
    return ((a[0::2] - 127.5) + 1j * (a[1::2] - 127.5)).astype(np.complex64) / 127.5


def tune_key(fc_hz):
    return f"{fc_hz / 1e6:g}"


def judge(radio, fc_hz, comb_db, pps_db, pps_ok_len, expect, comb_min, pps_min):
    """Pure verdict.  Returns (ok, summary, detail)."""
    e = (expect.get(radio, {}) or {}).get(tune_key(fc_hz))
    comb_present = comb_db is not None and comb_db >= comb_min
    pps_present = pps_db is not None and pps_ok_len and pps_db >= pps_min
    parts, ok = [], True
    if e is None:
        parts.append("no expectation for this tune -- reported, not judged")
    else:
        for name, want, have, val in (("comb", e.get("comb"), comb_present, comb_db), ("pps", e.get("pps"), pps_present, pps_db)):
            if want is True and not have:
                ok = False; parts.append(f"{name} EXPECTED, ABSENT ({val})")
            elif want is False and have:
                ok = False; parts.append(f"{name} expected absent, PRESENT ({val})")
    summ = (f"{radio} {fc_hz/1e6:.3f} MHz comb {comb_db:+.1f} dB" if comb_db is not None else f"{radio} {fc_hz/1e6:.3f} MHz comb n/a") + \
           (f", pps parity {pps_db:+.1f} dB" if pps_db is not None else ", pps n/a (capture < 5 s)") + \
           ("" if not parts else " -- " + "; ".join(parts))
    return ok, summ, {"comb_db": comb_db, "pps_parity_db": pps_db, "comb_present": comb_present, "pps_present": bool(pps_present),
                      "expect": e}


def analyse(iq_path, meta):
    import require_signals as RS
    # refuse a record this arm does not understand (2026-12-18): the Airspy worker's shared int16 stream, or a non-u8 format
    if meta.get("iq_shared") or (meta.get("format") is not None and not str(meta.get("format")).startswith("u8 IQ")):
        raise ValueError(f"capture {meta.get('id')}: iq_shared={meta.get('iq_shared')} format={meta.get('format')!r}: not a u8 per-segment capture -- refused")
    x = from_u8(np.fromfile(iq_path, dtype=np.uint8))
    rate = float(meta["rate_hz"])
    if abs(rate / COMB_HZ - round(rate / COMB_HZ)) > 1e-9:
        return None, None, False, RS
    comb = float(RS.comb_grid_db(x, rate, COMB_HZ))
    long_enough = x.size / rate >= RS.PPS_SPLIT_MIN_SECS
    pps = float(RS.pps_parity_db(x, rate)) if long_enough else None
    return comb, pps, long_enough, RS


class Expect:
    def __init__(self, path):
        self.path, self.m, self.d = path, None, {}
    def get(self):
        if self.path and os.path.exists(self.path):
            mt = os.path.getmtime(self.path)
            if mt != self.m:
                with open(self.path) as f: self.d = json.load(f)
                self.m = mt
        return self.d


CLIP_FRAC_MAX = 1e-4      # fraction of samples at the rail above which a capture is NOT scored (2026-10-30).  A CHOSEN
                          # constant: its effect on comb contrast is unmeasured; every report records clip_frac and the gate.


def clip_gate(cap, max_frac=CLIP_FRAC_MAX):
    """A capture compressed at the converter is not evidence about the comb either way: clipping spreads energy into the
    floor and lowers the contrast for a reason that is neither the watermark nor the injector (Hardy, 2026-10-30).  Gated
    on clip_frac -- HOW MUCH -- never on adc_peak, which only says whether anything touched the rail: NANO1 at 162.55 MHz
    read peak 1.0 with clip_frac 8e-8 (one code in 24.6 M) on 10-30, an unclipped capture a peak gate would have
    discarded.  ⚠ SCOPE (Caleb): clip_frac counts rail codes in the RTL's OUTPUT samples, after the RTL2832's DDC and
    decimation.  An overload at the ADC UPSTREAM of the DDC need not leave rail codes (CLAUDE.md, "clip check tuned to DC"),
    so a pass means "no output-rail clipping", never "no overload".  Returns (scored, reason).  Unknown or NaN clip_frac
    scores (the old behaviour) and says so."""
    cf = cap.get("clip_frac")
    try: cf = None if cf is None else float(cf)
    except (TypeError, ValueError): cf = None
    if cf is None or cf != cf:
        return True, "clip_frac unknown"
    if float(cf) > max_frac:
        return False, f"CLIPPED: clip_frac {float(cf):.2e} > {max_frac:.0e} (peak {cap.get('adc_peak')}): not scored"
    return True, f"clip_frac {float(cf):.1e}"


def run(sock_path, expect_path, item_prefix="watermark"):
    ex = Expect(expect_path)
    skipped = {}              # health key -> clipped captures skipped since the last scored one
    expired = []              # times a raw was gone before analysis (spool:expired)
    while True:
        try:
            c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); c.connect(sock_path); f = c.makefile("r")
            send = lambda m: c.sendall((json.dumps(m) + "\n").encode())
            send({"hello": {"observer": "watermark", "version": VERSION, "arms": []}})
            send({"subscribe": {"all": True}})
            print(f"connected to {sock_path}; judging items starting '{item_prefix}'", flush=True)
            for line in f:
                m = json.loads(line)
                cap = m.get("capture")
                if not cap or not cap.get("ok") or not str(cap.get("item", "")).startswith(item_prefix) or not cap.get("iq"):
                    continue
                try:
                    key = f"watermark:{cap['device']}:{tune_key(float(cap['fc_hz']))}"
                    scored, why_clip = clip_gate(cap)
                    if not scored:
                        # no verdict: the key goes STALE after max_age_s if clipping persists (honest: unverified), and the
                        # count and numbers ride on the next scored report (a gate is data, CLAUDE.md)
                        skipped[key] = skipped.get(key, 0) + 1
                        print(f"SKIP {key}: {why_clip}", flush=True); continue
                    meta = json.load(open(cap["meta"])) if cap.get("meta") else cap
                    try:
                        comb, pps, longok, RS = analyse(cap["iq"], meta)
                    except FileNotFoundError:
                        send(expired_health(expired, "watermark", cap["iq"])); print(f"EXPIRED {cap['iq']}", flush=True); continue
                    ok, summ, det = judge(cap["device"], float(cap["fc_hz"]), comb, pps, longok, ex.get(), RS.COMB_MIN_DB, RS.PPS_MIN_SPLIT_DB)
                    det.update({"adc_peak": cap.get("adc_peak"), "adc_rms": cap.get("adc_rms"), "clip_frac": cap.get("clip_frac"),
                                "clip_gate": why_clip, "clipped_skipped_before": skipped.pop(key, 0), "capture": cap.get("meta")})
                    send({"health": {"key": key, "ok": ok,
                                     "summary": summ, "detail": det, "max_age_s": 900, "t": time.time()}})
                    print(("OK   " if ok else "FAIL ") + summ, flush=True)
                except Exception as e:
                    print(f"analysis fault on {cap.get('iq')}: {type(e).__name__}: {e}", flush=True)
        except Exception as e:
            print(f"bbgld connection fault: {type(e).__name__}: {e}; retry in 5 s", flush=True)
            time.sleep(5)


def _selftest():
    # spool:expired (2026-11-07): a raw gone before analysis raises FileNotFoundError, which the loop turns into a named alarm
    st = []
    try:
        analyse("/nonexistent/raw-gone-before-decode.iq", {"rate_hz": 2.048e6, "fc_hz": 300e6}); raise AssertionError("no error")
    except FileNotFoundError: pass
    try:
        analyse("/nonexistent/x.cs16", {"rate_hz": 6e6, "fc_hz": 30.048e6, "iq_shared": True, "format": "int16 IQ"}); raise AssertionError("iq_shared accepted")
    except ValueError: pass
    try:
        analyse("/nonexistent/raw-gone-before-decode.iq", {"rate_hz": 2.048e6, "fc_hz": 300e6}); raise AssertionError("no error")
    except FileNotFoundError:
        h = expired_health(st, "watermark", "/x/a.iq", now=1000.0)["health"]
    expired_health(st, "watermark", "/x/b.iq", now=1500.0); h2 = expired_health(st, "watermark", "/x/c.iq", now=5000.0)["health"]
    assert h["key"] == "spool:expired:watermark" and h["ok"] is False and "1 in the last hour" in h["summary"], h
    assert "2 in the last hour" in h2["summary"], h2          # the 1000 s event aged out of the hour, 1500 and 5000 remain
    sys.path.append(TOOLS); import require_signals as RS
    # clip gate: FIRED on a compressed capture, and PASSES the 10-30 rail-touching-but-unclipped case a peak gate would drop
    sc, w = clip_gate({"clip_frac": 2.7e-3, "adc_peak": 1.0}); assert not sc and "CLIPPED" in w, w
    sc, w = clip_gate({"clip_frac": 8.1e-8, "adc_peak": 1.0}); assert sc, w           # peak 1.0, one code in 24.6 M: scored
    sc, w = clip_gate({"adc_peak": 1.0}); assert sc and "unknown" in w, w             # no clip_frac: old behaviour, said so
    sc, w = clip_gate({"clip_frac": float("nan")}); assert sc and "unknown" in w, w   # NaN: unknown, not "clip_frac nan"
    exp = {"rtl-X": {"162.55": {"comb": True, "pps": "unresolvable"}, "519": {"comb": False}}}
    ok, s, _ = judge("rtl-X", 162.55e6, 36.3, 5.4, True, exp, RS.COMB_MIN_DB, RS.PPS_MIN_SPLIT_DB)
    assert ok and "comb +36.3" in s
    ok, s, _ = judge("rtl-X", 162.55e6, 2.1, 0.5, True, exp, RS.COMB_MIN_DB, RS.PPS_MIN_SPLIT_DB)
    assert not ok and "comb EXPECTED, ABSENT" in s, s                      # the loss we exist to catch
    ok, s, _ = judge("rtl-X", 519e6, 20.0, None, False, exp, RS.COMB_MIN_DB, RS.PPS_MIN_SPLIT_DB)
    assert not ok and "expected absent, PRESENT" in s
    ok, s, _ = judge("rtl-X", 100e6, 30.0, None, False, exp, RS.COMB_MIN_DB, RS.PPS_MIN_SPLIT_DB)
    assert ok and "not judged" in s                                         # no expectation: reported, not failed
    # synthetic: a real 32 kHz square comb in noise, through the actual detector and the u8 round trip
    rate, n = 2.048e6, 1 << 18; t = np.arange(n) / rate
    # NOT a 50 % square: that has odd harmonics only, so half the on-grid points are empty and the median detector reads
    # it weak. Real VHF/UHF captures carry both parities (duty asymmetry n*delta is large there); a 30 % pulse does too.
    sq = ((t * 32000) % 1.0 < 0.3).astype(np.float32) - 0.3; x = (0.05 * sq + 0.02 * (np.random.default_rng(1).normal(size=n) + 1j * np.random.default_rng(2).normal(size=n))).astype(np.complex64)
    v = np.empty(2 * n, np.float32); v[0::2] = x.real; v[1::2] = x.imag
    u = np.clip(np.round(v * 127.5 + 127.5), 0, 255).astype(np.uint8)
    on = RS.comb_grid_db(from_u8(u), rate, COMB_HZ)
    noise = (0.02 * (np.random.default_rng(3).normal(size=n) + 1j * np.random.default_rng(4).normal(size=n))).astype(np.complex64)
    off = RS.comb_grid_db(noise, rate, COMB_HZ)
    assert on >= RS.COMB_MIN_DB > off, (on, off)
    print(f"selftest OK -- judge fires on loss, on unexpected presence, stays silent without expectation; synthetic comb {on:+.1f} dB vs noise {off:+.1f} dB")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="bbgad@watermark -- continuous RF proof of the watermark")
    ap.add_argument("--sock", default="/run/bbgld/bbgad.sock")
    ap.add_argument("--expect", default="/etc/bbg/watermark-expect.json")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: _selftest()
    else: run(a.sock, a.expect)
