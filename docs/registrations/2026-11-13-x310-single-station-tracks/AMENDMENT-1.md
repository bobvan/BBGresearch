# AMENDMENT-1 to the frozen scorer (89785958...), registered 2026-11-13T18:40:29Z
New scorer sha256: 9ad1d2dc5edf517ddde2004179c20132af237f890d6ef86b28126803cc6b31fb  (tools/x310track_score.py)

## What had been seen when this was written
- The 60 s SHAKEDOWN of 114.55 MHz (x310track_1794594358): scored with the frozen scorer (valid; phase refused; "VOR-like
  False"), and its 4 kS/s spectrum near the carrier looked at once (lines ~0.51 Hz apart, each with +-30 Hz sidebands).
- NOT seen: any of the three 30-minute tracks C1-C3. C1 was still recording.

## Changes, each a repair of an estimator that could not work, none a threshold moved toward a result
1. Phase unwrap at 100 Hz (limit 1.5 rad) when the carrier is >= 32 dB in 1 Hz; 10 Hz as before below that. Reason: the
   shakedown carried a ~2 rad, ~0.5 Hz phase swing, which a 10 Hz unwrap with a 1 rad limit refuses. The stability
   estimators and their taus are unchanged; the phase is averaged back to 10 Hz first.
2. Modulation (30 Hz AM, the 1020 Hz tone) is read from the COHERENT amplitude, with the tracked phase as reference. Reason:
   an envelope loses a weak modulation to noise.
3. The identifier is decoded after FOLDING the keyed tone power at its own repetition period (epoch-folding search, 5-35 s,
   found only at >= 12 robust sd over ~12,000 trials; noise alone reached 5.8 in the selftest, a synthetic identifier 75).
   IDENTIFIED iff a period is found AND the marks stand >= 5 sd of the folded noise AND the cycle decodes to 2-4 letters
   with no unknown symbol. Reason: at this level a single pass of the identifier is ~0 dB per 10 ms; it cannot be read
   unfolded. Letters are reported; matching them to a station is still a person's job against FAA data.
4. The 9960 Hz subcarrier is tested ONLY where a track carries it as extra carriers (<name>_subhi / <name>_sublo), by
   in-band excess >= 0.5 dB on both; otherwise the result says NOT TESTED. Reason: the frozen envelope test worked in a
   25 kHz band where this carrier is ~10 dB below the noise, so its "absent" was the detector's failure. C1-C3 were
   launched without subcarrier entries, so they will read NOT TESTED; "VOR-like" for them rests on 30 Hz AM alone and
   says so.
Selftest: a synthetic VOR at the shakedown's level with the same phase swing is tracked, shows 30 Hz AM and decodes "DPA";
the same carrier unmodulated is rejected.
