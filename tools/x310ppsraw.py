#!/usr/bin/env python3
"""x310ppsraw -- CAPTURE-ONLY record for the X310's absolute receive delay (DDC group delay) against the GNSSDO+ PPS.

Caleb, 2026-10-29, for the calibration paper's re-measurement on the GNSSDO+ reference (the +1767.2 ns of 08-31 rests
on the retired M600 pulse).  It records raw, PPS-referenced IQ windows around each second boundary, and saves them.
The pulse-folding analysis is done OFFLINE afterwards, so an unattended first run cannot publish a wrong number:
`docs/reference/folding-a-pulse-against-absolute-time.md` lists eight ways that analysis has gone wrong before.

WIRING THIS ASSUMES (check before running):
  * The X310 is on the GNSSDO+ 10 MHz and PPS (clock_source = time_source = external). That is ASSERTED, refusing
    otherwise.
  * A COPY of the same GNSSDO+ PPS, through >= 30 dB of pad, enters the daughterboard on --subdev (default B:0).
    ⚠ 2026-10-29 (the lead): slot B is a BasicRX, NOT a second WBX -- subdevs read A:0 'WBX-120 RX+GDB', B:0 'BasicRX (0)',
    B:1 'BasicRX (1)'. A BasicRX has no mixer and no synthesizer, which suits a PPS edge, and its antenna names are not
    RX2. So --antenna defaults to the frontend's own (read back and recorded) and --freq to 0 (the DDC only). A WBX
    run needs --subdev A:0 --antenna RX2 --freq 50e6, and is refused below 1 MHz.
  * Its cable lengths, PPS-IN and RX, are recorded by hand in the run notes. The measured delay is
    DDC + (RX cable - PPS-IN cable).
  * WITH A PPS DISTRIBUTION AMP (2026-10-29: the GNSSDO+ has no spare PPS output, and a third tee branch could load the
    PPS below the X310's or the i210 SDP2's threshold, so don't do that): put BOTH legs on amp outputs (out 1 -> X310
    PPS-IN, out 3 -> DC block -> >= 30 dB pad -> the BasicRX in slot B (B:0, its own antenna), out 2 -> SDP2). The amp's output-to-output skew then adds:
    delay = DDC + (RX cable - PPS-IN cable) + skew(out_RX - out_PPSIN).
    SWAP TEST: run twice, the second with ONLY outs 1 and 3 swapped at the amp (cables unchanged). The skew changes sign,
    so the mean is DDC + the cable difference, and half the difference is the skew. The amp's spec is then a
    cross-check, not an assumption. The script re-latches the PPS at start, so the brief loss during the swap is harmless.

WHAT IT DOES:
  1. set_time_next_pps(0) on a fresh PPS edge, then waits 2 s and checks get_time_last_pps() is a whole second.
  2. For each of --seconds seconds, and alternating the rates in --rates (A B A B ...), a TIMED single-shot capture
     starting --pre-s before the second boundary, --win-s long.
  3. Every packet is placed by its OWN timestamp (full and frac kept apart, never one double), and every error code is
     checked. A shot with any error or hole, or a peak >= 0.9 of full scale ('clip'), is SAVED and flagged, never silently used.
  2b. --dither-ns D (2026-10-30): the timed start steps EARLIER by k*D ns, k = 0..15, one k per rate cycle. Leg 1 (no
     dither) put the spike at sample +23 in all 120 shots, so it only bounds the arrival to +-0.5 sample (+-40 ns at
     12.5 MS/s). With D = one master-clock tick, the shot where the spike moves to the next output sample locates the
     arrival to one tick, IF the DDC's decimation phase follows the timed start (the run itself shows whether it does).
  4. It saves one .npz per run: complex64 shots, per-shot t0 (full, frac), rate, flags, ADC peak, the device's
     clock/time source, the subdev, antenna, gain, LO, and this file's sha256.
  5. It aborts the run on the first overflow at 12.5 MS/s (the eth1/igb rate is unmeasured). It never touches the
     link (no ip link, no NIC reset).

  x310ppsraw.py [--subdev B:0] [--antenna <default>] [--freq 0] [--gain 0] [--rates 12.5e6,6.25e6] [--seconds 120]
                [--pre-s 0.001] [--win-s 0.004] [--out -]
  RUN FROM gt, streaming the record off MadHat:
    ssh MadHat 'cd ~/bbg/prod/tools && python3 x310ppsraw.py' > ~/x310ppsraw/x310ppsraw-$(date -u +%Y%m%dT%H%M%SZ).npz
  (progress goes to stderr; the .npz alone goes to stdout).  ~50 MB at the defaults (120 shots x 4 ms, complex64).
  x310ppsraw.py --help        (no hardware is touched: arguments are parsed before UHD is imported)
"""
import argparse, hashlib, json, os, sys, time

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--addr", default="addr=192.168.10.2")
ap.add_argument("--subdev", default="B:0", help="the WBX that receives the PPS copy")
ap.add_argument("--antenna", default="", help="'' keeps the frontend's default; must be one of get_rx_antennas()")
ap.add_argument("--freq", type=float, default=0.0, help="tune, Hz: the DDC only on a BasicRX (default 0); the LO on a WBX, where the 09-10 two-rate runs used 50e6")
ap.add_argument("--gain", type=float, default=0.0)
ap.add_argument("--rates", default="12.5e6,6.25e6")
ap.add_argument("--seconds", type=int, default=120)
ap.add_argument("--pre-s", type=float, default=0.001)
ap.add_argument("--dither-ns", type=float, default=0.0, help="step the timed start EARLIER by k*this many ns, k = 0..--dither-steps-1, one k per rate cycle; must be a whole number of master-clock ticks (5 ns at 200 MHz). 0 = off")
ap.add_argument("--dither-steps", type=int, default=16, help="16 x 5 ns spans one 12.5 MS/s sample")
ap.add_argument("--win-s", type=float, default=0.004)
ap.add_argument("--out", default="-", help="'-' (default) writes the .npz to STDOUT, so it streams to the calling host and never touches the X310 host's SD card (MadHat's card is congested, 2026-10-29); otherwise a directory")
ap.add_argument("--holder", default="caleb-x310ppsraw")
ap.add_argument("--caller-holds-usrp", action="store_true", help="the CALLER already holds the usrp radiolock for this session (the lead's unattended run): do not take it again")
a = ap.parse_args()
rates = [float(r) for r in a.rates.split(",")]
if max(rates) > 12.5e6: sys.exit("x310ppsraw: refusing a rate above 12.5 MS/s (eth1/igb rate unmeasured)")

import numpy as np
import uhd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from radiolock import radio

CLIP = 0.9   # per-shot peak at or above this is flagged 'clip': saved, never used
SHA = hashlib.sha256(open(__file__, "rb").read()).hexdigest()


def capture(u, st, rate, t_full, t_frac, n):
    """One timed single shot of n samples starting at (t_full, t_frac); each packet placed by its own timestamp."""
    buf = np.zeros(n, np.complex64); filled = np.zeros(n, bool)
    cmd = uhd.types.StreamCMD(uhd.types.StreamMode.num_done); cmd.num_samps = n; cmd.stream_now = False
    cmd.time_spec = uhd.types.TimeSpec(int(t_full), float(t_frac))
    st.issue_stream_cmd(cmd)
    md = uhd.types.RXMetadata(); tmp = np.zeros((1, st.get_max_num_samps()), np.complex64)
    errs = []; deadline = time.time() + 5.0
    while time.time() < deadline:
        k = st.recv(tmp, md, 3.0)
        ec = str(md.error_code).split(".")[-1].lower()
        if ec not in ("none",): errs.append(ec)
        if ec == "timeout": break
        if k:
            tf, tr = md.time_spec.get_full_secs(), md.time_spec.get_frac_secs()
            idx = int(round(((tf - t_full) + (tr - t_frac)) * rate))
            lo, hi = max(idx, 0), min(idx + k, n)
            if hi > lo:
                buf[lo:hi] = tmp[0, lo - idx:hi - idx]; filled[lo:hi] = True
        if md.end_of_burst or filled.all(): break
    return buf, filled, errs


def main():
    if a.out != "-": os.makedirs(a.out, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    import contextlib
    lock = contextlib.nullcontext() if a.caller_holds_usrp else radio(a.holder, "X310 PPS-referenced raw windows for the DDC delay (capture only)", device="usrp")
    with lock:
        u = uhd.usrp.MultiUSRP(a.addr)
        u.set_clock_source("external"); u.set_time_source("external"); time.sleep(1.5)
        cs, ts = u.get_clock_source(0), u.get_time_source(0)
        if cs != "external" or ts != "external": sys.exit(f"refusing: clock_source={cs} time_source={ts}")
        u.set_rx_subdev_spec(uhd.usrp.SubdevSpec(a.subdev))
        fe = u.get_rx_subdev_name(0); ants = list(u.get_rx_antennas(0))
        if "WBX" in fe and a.freq < 1e6: sys.exit(f"refusing: {fe} is a WBX and --freq {a.freq} is below 1 MHz (Hz, e.g. 50e6)")
        if a.antenna:
            if a.antenna not in ants: sys.exit(f"refusing: antenna {a.antenna!r} not on {fe}; it has {ants}")
            u.set_rx_antenna(a.antenna, 0)
        u.set_rx_gain(a.gain, 0)
        ant_rb, gain_rb = u.get_rx_antenna(0), u.get_rx_gain(0)
        mcr = u.get_master_clock_rate(); tick_ns = 1e9 / mcr
        if a.dither_ns and abs(a.dither_ns / tick_ns - round(a.dither_ns / tick_ns)) > 1e-6:
            sys.exit(f"refusing: --dither-ns {a.dither_ns} is not a whole number of {tick_ns:g} ns master-clock ticks (it would be rounded silently)")
        print(f"frontend {fe!r} antennas {ants} using {ant_rb!r} gain {gain_rb}", file=sys.stderr, flush=True)
        # SET THE TIME FROM THE PPS (the 09-24 trap: without this, t0 is device uptime, not GPS)
        last = u.get_time_last_pps().get_full_secs()
        t_w = time.time() + 2.0
        while u.get_time_last_pps().get_full_secs() == last and time.time() < t_w: time.sleep(0.01)
        if u.get_time_last_pps().get_full_secs() == last: sys.exit("refusing: no PPS edge seen on the X310's PPS input in 2 s")
        u.set_time_next_pps(uhd.types.TimeSpec(0.0)); time.sleep(2.2)
        tl = u.get_time_last_pps()
        if abs(tl.get_frac_secs()) > 1e-9 or tl.get_full_secs() < 1:
            sys.exit(f"refusing: time not latched to the PPS (last_pps {tl.get_full_secs()} + {tl.get_frac_secs()})")
        shots, meta = [], []
        for i in range(a.seconds):
            rate = rates[i % len(rates)]
            if abs(u.get_rx_rate(0) - rate) > 1: u.set_rx_rate(rate, 0)
            rr = u.get_rx_rate(0)
            if i < len(rates): u.set_rx_freq(uhd.types.TuneRequest(a.freq), 0); freq_rb = u.get_rx_freq(0)
            st = u.get_rx_stream(uhd.usrp.StreamArgs("fc32", "sc16"))
            now = u.get_time_now(); sec = now.get_full_secs() + 2       # a boundary safely in the future
            n = int(round(a.win_s * rr))
            off = ((i // len(rates)) % a.dither_steps) * a.dither_ns * 1e-9
            buf, filled, errs = capture(u, st, rr, sec - 1, 1.0 - a.pre_s - off, n)
            del st
            flag = "ok" if (filled.all() and not errs) else ("overflow" if "overflow" in errs else "hole" if not filled.all() else ",".join(errs))
            # a BasicRX is a bare ADC (no attenuator; Hardy's H3): at --freq 0 this peak IS the DC-tuned clip check
            if flag == "ok" and buf.size and float(np.max(np.abs(buf))) >= CLIP: flag = "clip"
            shots.append(buf); meta.append({"boundary_s": int(sec), "t0_full": int(sec - 1), "t0_frac": 1.0 - a.pre_s - off, "dither_s": off,
                                            "rate": rr, "flag": flag, "errs": errs, "adc_peak": float(np.max(np.abs(buf))) if buf.size else None})
            if flag == "overflow" and rr >= 12.5e6:
                print(f"ABORT: overflow at {rr/1e6} MS/s on shot {i}", file=sys.stderr, flush=True); break
            print(f"shot {i:3d} rate {rr/1e6:5.2f} MS/s boundary {sec} flag {flag} peak {meta[-1]['adc_peak']:.3f}", file=sys.stderr, flush=True)
        cond = {"tool": "x310ppsraw.py", "sha256": SHA, "addr": a.addr, "subdev": a.subdev, "frontend": fe, "antennas": ants,
                "antenna": ant_rb, "freq_hz": a.freq, "freq_readback_hz": freq_rb, "gain_db": a.gain, "gain_readback_db": gain_rb, "clock_source": cs, "time_source": ts, "pre_s": a.pre_s, "win_s": a.win_s, "dither_ns": a.dither_ns, "dither_steps": a.dither_steps, "master_clock_hz": mcr,
                "utc": stamp, "note": "delay = DDC + (RX cable - PPS-IN cable); record both cable lengths by hand"}
        arrs = dict(meta=json.dumps(meta), cond=json.dumps(cond), **{f"s{i}": s for i, s in enumerate(shots)})
        if a.out == "-":
            import io
            b = io.BytesIO(); np.savez(b, **arrs); sys.stdout.buffer.write(b.getvalue()); sys.stdout.buffer.flush()
            print(f"streamed {b.tell()} bytes to stdout", file=sys.stderr, flush=True)
        else:
            path = os.path.join(a.out, f"x310ppsraw-{stamp}.npz"); np.savez(path, **arrs)
            print("saved", path, file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
