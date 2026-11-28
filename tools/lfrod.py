#!/usr/bin/env python3
"""One short, lean RSPduo capture at LF through a named antenna port, under the rspduo lock (Hardy, 2026-11-27).

For the WWVB look on MadHat with a ferrite rod on the Hi-Z port.  The lead's conditions are built in: it refuses
during minutes :27-:34 and 13:35-13:45Z, refuses below a memory floor, writes raw only to /dev/shm, takes the
lock before opening the device, and appends one JSON line per capture (start, stop, port, frequency) to a log.
argparse handles -h before any hardware is touched.
"""
import argparse, json, os, sys, time
import numpy as np

def mem_available_mb():
    for l in open('/proc/meminfo'):
        if l.startswith('MemAvailable'):
            return int(l.split()[1]) / 1024.0
    return 0.0

def blackout(t=None):
    g = time.gmtime(t)
    if 27 <= g.tm_min <= 34: return 'minute :27-:34 (X310 block start)'
    if g.tm_hour == 13 and 35 <= g.tm_min <= 45: return '13:35-13:45Z (daily archive)'
    return None

def band_db(f, p, lo, hi):
    m = (f >= lo) & (f < hi)
    return 10 * np.log10(np.median(p[m]) + 1e-30) if m.any() else float('nan')

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--label', required=True)
    ap.add_argument('--antenna', default='Tuner 1 Hi-Z')
    ap.add_argument('--freq', type=float, default=75e3)
    ap.add_argument('--rate', type=float, default=250e3)
    ap.add_argument('--secs', type=float, default=8.0)
    ap.add_argument('--ifgr', type=float, default=40.0)
    ap.add_argument('--rfgr', type=float, default=0.0)
    ap.add_argument('--tools', default=os.path.expanduser('~/bbg/prod/tools'))
    ap.add_argument('--out', default='/dev/shm/hardy-lf')
    ap.add_argument('--log', default=os.path.expanduser('~/hardy-lf/captures.jsonl'))
    ap.add_argument('--min-mem-mb', type=float, default=2000.0)
    ap.add_argument('--max-ram-mb', type=float, default=300.0)
    ap.add_argument('--restore', action='store_true', help='only: open under the lock, select --antenna, read it back, close')
    a = ap.parse_args()
    if a.restore:
        if blackout(): sys.exit('REFUSED: ' + blackout())
        sys.path.insert(0, a.tools)
        from radiolock import radio
        import rspcap
        with radio('hardy', 'restore antenna selection to %s' % a.antenna, resource='driver=sdrplay'):
            r = rspcap.Rsp(rate=a.rate, freq=a.freq, antenna=a.antenna, ifgr=a.ifgr, rfgr=a.rfgr)
            got = r.antenna; r.close()
        rec = {'label': a.label, 'restore': True, 'antenna_readback': got, 't_utc': time.strftime('%FT%TZ', time.gmtime())}
        os.makedirs(os.path.dirname(a.log), exist_ok=True)
        with open(a.log, 'a') as fh: fh.write(json.dumps(rec) + '\n')
        print(json.dumps(rec)); return

    b = blackout()
    if b: sys.exit('REFUSED: ' + b)
    mem = mem_available_mb()
    if mem < a.min_mem_mb: sys.exit('REFUSED: MemAvailable %.0f MB < %.0f' % (mem, a.min_mem_mb))
    sys.path.insert(0, a.tools)
    from radiolock import radio
    import rspcap
    os.makedirs(a.out, exist_ok=True); os.makedirs(os.path.dirname(a.log), exist_ok=True)

    rec = {'label': a.label, 'host': os.uname().nodename, 'mem_available_mb_before': round(mem)}
    with radio('hardy', 'LF rod look, %s, short captures' % a.antenna, resource='driver=sdrplay'):
        rec['t_open_utc'] = time.strftime('%FT%TZ', time.gmtime())
        r = rspcap.Rsp(rate=a.rate, freq=a.freq, antenna=a.antenna, ifgr=a.ifgr, rfgr=a.rfgr)
        try:
            rec['conditions'] = r.conditions()
            n = int(r.rate * a.secs)
            cap = int(a.max_ram_mb * 1e6 / 16)            # complex64 out + int16 buffers, with margin
            if n > cap: n = cap
            rec['nsamp'] = n
            rec['t_start_utc'] = time.strftime('%FT%TZ', time.gmtime())
            iq, rep = r.capture(n)
            t_ret = time.time()
            # Host time of the FIRST kept sample, estimated as (return time - n/rate).  It is late by the driver's
            # buffer latency (unmeasured; expect tens of ms), so it bounds alignment to the UTC second, no better.
            rec['t_first_sample_host_est'] = t_ret - n / float(r.rate)
            rec['t_first_sample_note'] = 'return time minus n/rate; late by unmeasured buffer latency'
            rec['t_stop_utc'] = time.strftime('%FT%TZ', time.gmtime())
        finally:
            r.close()
        rec['t_close_utc'] = time.strftime('%FT%TZ', time.gmtime())
    rec['report'] = {k: (v if not isinstance(v, (np.floating, np.integer)) else float(v)) for k, v in rep.items()
                     if isinstance(v, (int, float, bool, str, list, np.floating, np.integer))}
    fs, fc = float(rec['conditions']['rate_hz']), float(rec['conditions']['freq_hz'])
    # rspcap.Rsp.capture already returns full-scale-1 complex64 (found on the first capture, 2026-11-27).
    scale = 32768.0 if np.abs(iq.real).max() > 2.0 else 1.0
    x = iq / scale; rec['input_scale_divisor'] = scale
    rec['adc_peak'] = float(max(np.abs(x.real).max(), np.abs(x.imag).max()))
    rec['adc_rms'] = float(np.sqrt((np.abs(x) ** 2).mean()))
    rec['clip_frac'] = float(((np.abs(x.real) >= 0.9997) | (np.abs(x.imag) >= 0.9997)).mean())
    raw = os.path.join(a.out, a.label + '.c64'); iq.tofile(raw); rec['raw'] = raw

    # Coarse spectrum: Welch, ~30 Hz cells; then the band profile that shows a tuned rod's hump.
    nfft = 1 << 13; w = np.hanning(nfft); k = len(x) // nfft
    P = np.zeros(nfft)
    for i in range(k):
        P += np.abs(np.fft.fftshift(np.fft.fft(x[i * nfft:(i + 1) * nfft] * w))) ** 2
    P /= max(k, 1); f = fc + np.fft.fftshift(np.fft.fftfreq(nfft, 1 / fs))
    rec['rbw_hz'] = fs / nfft
    edges = [20e3, 30e3, 40e3, 50e3, 55e3, 58e3, 62e3, 65e3, 70e3, 80e3, 90e3, 100e3, 110e3, 130e3, 150e3, 180e3]
    rec['band_median_db'] = {'%g-%g kHz' % (lo / 1e3, hi / 1e3): round(band_db(f, P, lo, hi), 2)
                             for lo, hi in zip(edges[:-1], edges[1:]) if lo >= f[0] and hi <= f[-1]}
    top = np.argsort(P)[-12:][::-1]
    rec['top_lines'] = [[round(float(f[i]), 1), round(10 * np.log10(P[i]), 1)] for i in top]

    # WWVB: full-length FFT.  (1) carrier cell at 60 kHz against the median of +-200 Hz; the search window +-20 Hz
    # allows 300 ppm of receiver error, and the score is quoted with the number of bins searched.
    # (2) the SQUARED signal: WWVB's BPSK removes much of the carrier, squaring puts a line at 2 x offset.
    N = len(x); W = np.hanning(N)
    def line_score(sig, f0, half=20.0, wide=200.0):
        S = np.abs(np.fft.fft(sig * W)) ** 2; ff = np.fft.fftfreq(N, 1 / fs)
        m = np.abs(ff - f0) <= half; mw = (np.abs(ff - f0) <= wide) & ~m
        i = np.argmax(S[m]); return (float(ff[m][i] - f0), float(10 * np.log10(S[m][i] / np.median(S[mw]))), int(m.sum()))
    # (0) BAND POWER in +-5 Hz (survives the BPSK), like for like at controls clear of the comb's 64 kHz line.
    S0 = np.abs(np.fft.fft(x * W)) ** 2; ff0 = np.fft.fftfreq(N, 1 / fs)
    def bandpow(f0, half=5.0):
        return float(10 * np.log10(S0[np.abs(ff0 - (f0 - fc)) <= half].mean()))
    rec['band_power_pm5hz_db'] = {'60k': round(bandpow(60e3), 2), '57k': round(bandpow(57e3), 2),
                                  '61.5k': round(bandpow(61.5e3), 2), '58.5k': round(bandpow(58.5e3), 2)}
    # (c) envelope of a +-50 Hz band at 60 kHz and at 57 kHz, in 0.1 s steps: WWVB drops ~17 dB at each second.
    def envelope(f0, bw=50.0, step=0.1):
        t = np.arange(N) / fs; y = x * np.exp(-2j * np.pi * (f0 - fc) * t)
        m = int(fs * step); k2 = N // m
        return [round(float(10 * np.log10((np.abs(y[i * m:(i + 1) * m].mean()) ** 2) + 1e-30)), 1) for i in range(k2)]
    rec['envelope_60k_db_per_0.1s'] = envelope(60e3); rec['envelope_57k_db_per_0.1s'] = envelope(57e3)
    for name, f0 in [('wwvb_60k', 60e3), ('control_57k', 57e3), ('control_61.5k', 61.5e3)]:
        d, s, nb = line_score(x, f0 - fc); rec[name] = {'offset_hz': round(d, 3), 'max_over_median_db': round(s, 2), 'bins': nb}
    # Squaring test done NARROWBAND: mix to 0, boxcar to 200 Hz (so only +-100 Hz of noise is squared), square, FFT.
    # A 180-degree keyed carrier gives a line at 2 x its residual offset; score = max over median of the 200 Hz span.
    def squared_line(f0, dec_hz=200.0):
        t = np.arange(N) / fs; y = x * np.exp(-2j * np.pi * (f0 - fc) * t)
        m = int(fs / dec_hz); k2 = N // m; z = y[:k2 * m].reshape(k2, m).mean(axis=1)
        Z = np.abs(np.fft.fft(z * z * np.hanning(k2))) ** 2; fz = np.fft.fftfreq(k2, m / fs)
        i2 = int(np.argmax(Z)); return (float(fz[i2] / 2), float(10 * np.log10(Z[i2] / np.median(Z))), int(k2))
    for name, f0 in [('wwvb_squared_narrow', 60e3), ('control_sq_57k', 57e3), ('control_sq_61.5k', 61.5e3)]:
        d, sc, nb = squared_line(f0)
        rec[name] = {'carrier_offset_hz': round(d, 3), 'max_over_median_db': round(sc, 2), 'bins': nb}
    rec['fft_bin_hz'] = fs / N
    with open(a.log, 'a') as fh: fh.write(json.dumps(rec) + '\n')
    print(json.dumps(rec, indent=1))

if __name__ == '__main__':
    main()
