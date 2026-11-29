#!/usr/bin/env python3
"""Pilot look for REGISTRATION-fob1-friday (Survey, 2026-11-20; written before any pilot capture exists).
For one tuner-mode piece: is the ATSC 1.0 pilot PRESENT (strongest line within +-5 kHz of PILOT_HZ at least 20 dB over the
median of that span in the AVERAGE of the piece's 1 s periodograms), is the converter on its rails (rail_frac from the
sidecar, limit 1 %), and does the pilot's frequency differ between the first and second half of the piece (the thermal
check: 0.2 ppb = 0.04 Hz at 192 MHz).   usage: pilot_look.py PIECE.json PILOT_HZ"""
import sys, json, os, numpy as np
def read(jf):
    s = json.load(open(jf)); u = np.fromfile(os.path.join(os.path.dirname(os.path.abspath(jf)), s["file"]), np.uint8).astype(np.float32)
    return s, ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)) / 127.5, float(s["conditions"]["rate_hz"]), float(s["conditions"]["freq_hz"])
def pilot(x, fs, fc, f_pilot, DEC=10):
    t = np.arange(len(x)) / fs; y = x * np.exp(-2j * np.pi * (f_pilot - fc) * t); m = len(y) // DEC * DEC; z = y[:m].reshape(-1, DEC).mean(1); rate = fs / DEC
    B = int(rate); k = len(z) // B; w = np.hanning(B); P = (np.abs(np.fft.fftshift(np.fft.fft(z[:k * B].reshape(k, B) * w, axis=1), axes=1)) ** 2).mean(0); f = np.fft.fftshift(np.fft.fftfreq(B, 1 / rate))
    sel = np.abs(f) <= 5000; i = np.argmax(P[sel]); f0 = float(f[sel][i]); over = float(10 * np.log10(P[sel][i] / np.median(P[sel])))
    def fine(seg):
        n = len(seg); Z = np.abs(np.fft.fftshift(np.fft.fft(seg * np.hanning(n), 16 * n))); ff = np.fft.fftshift(np.fft.fftfreq(16 * n, 1 / rate)); mm = np.abs(ff - f0) <= 1.5; return float(ff[mm][np.argmax(Z[mm])])
    h = len(z) // 2; return f0, over, fine(z), fine(z[:h]), fine(z[h:])
if __name__ == "__main__":
    if len(sys.argv) < 3: print(__doc__); sys.exit(0)
    s, x, fs, fc = read(sys.argv[1]); fp = float(sys.argv[2]); f0, over, fa, f1, f2 = pilot(x, fs, fc, fp)
    print(f"{os.path.basename(sys.argv[1])}: {len(x)/fs:.1f} s, clean={s['report'].get('clean')}, peak {s['adc_peak']:.3f}, rail {s['rail_frac']:.3%} -> {'ON ITS RAILS: lower the gain' if s['rail_frac'] > 0.01 else 'not clipping'}; gain {s['conditions'].get('tuner_gain_db')} dB")
    print(f"   strongest line within +-5 kHz of {fp/1e6:.6f} MHz: {fa:+.2f} Hz ({fa/fp*1e6:+.3f} ppm incl. the tuner's own offset), {over:.1f} dB over the median -> pilot {'PRESENT' if over >= 20 else 'absent'}")
    print(f"   first half {f1:+.3f} Hz, second half {f2:+.3f} Hz: difference {f1 - f2:+.3f} Hz = {(f1 - f2)/fp*1e9:+.2f} ppb (0.2 ppb carried as a systematic; 1 ppb unusable)")
