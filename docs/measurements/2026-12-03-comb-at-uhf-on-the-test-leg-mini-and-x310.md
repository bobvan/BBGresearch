# The comb at UHF on the test leg: an Airspy Mini and the X310, a pad step, and two tunes

**2026-12-03, Caleb. MEASURED, every step registered before it was looked at.** Follows
`2026-12-03-airspy-mini-load-baseline-and-test-leg-first-look.md`, where the Mini did not see the comb at 587 MHz.

**Result:** at 611 MHz, an empty channel, the comb is on the test leg (the X310 sees it with a margin of 12.7 dB), and
the Airspy Mini sees it at gains 10/10/10 and above but **not at 5/5/5**. So the Mini's gain setting, not a blindness
of the receiver, is why it missed the comb tonight. At 587 MHz neither receiver saw it, but 587 MHz is inside an
occupied television channel (ch33), and that result is **not interpreted**.

Every claim is about **this Mini (airspy-2E9C7DD7), the X310 at FoB0, the test leg as Bob left it on 12-03, and the
gains named**.

## Conditions

- **Test leg:** the antenna and MadHat's watermark (comb at a PEROUT of 32,000 Hz; comb pad 13 dB except during the pad
  step) through a resistive two-way split. One port: the Airspy Mini on clkPoC3 (from 03:01Z). The other: the X310
  BasicRX until 03:57Z, then **direct to the X310's WBX TX/RX port** (Bob, 03:57Z); the DB8e stays on WBX RX2.
- **Mini:** 6 MS/s, one second, the first 65,536 samples skipped, resampled to 2.4 MS/s for detection; the clip read
  from the converter's own 12-bit samples. **X310:** WBX, 4 MS/s, two seconds, external 10 MHz and PPS asserted,
  receive only (no transmit call in the tool, read before the run), a fresh device per gain, loss judged on the
  receiver's timestamps (none lost).
- **Detection:** `tools/combverify.py`. SEEN = the best spacing is 32 or 64 kHz AND it beats each of 12.5, 25, 50 and
  100 kHz by 6 dB (8 and 16 kHz are submultiples of 32 kHz and score by construction).
- Every capture was taken between the readings of an overnight tinySA run on the same host; none of its readings was
  missed or short.

## 1. The pad step: the chain is linear, and 10 dB more comb is not enough at 587 MHz

Bob removed the 10 dB pad from MadHat's comb chain at 03:43Z and restored it at 03:48Z. Mini at 5/5/5:

| | comb lines at 30.5 MHz | 30.5 MHz | 91 MHz | 587 MHz |
|---|---|---|---|---|
| before (13 dB) | −88.0 dBFS | seen | not seen | not seen |
| pad out (3 dB) | −77.7 dBFS (+10.3 dB) | seen | **seen** | not seen |
| restored | −88.1 dBFS | seen | | |

The linearity condition (+10 ± 1.5 dB and back) held. The prediction that 587 MHz would appear with the pad out
**failed**.

## 2. The X310 on the same leg at 587 MHz: not seen either, and the tune is the reason

On WBX TX/RX, the port was shown from the RF (the DB8e on RX2 read 24.6 dB more in-band power at the same gain).
Comb NOT SEEN at gains 16.5 and 26.5 dB (margins +1.7 and +1.9 dB). **587 MHz is inside ch33 (584 to 590 MHz)**: the
comb competes there with the station's 8VSB signal, which the detector's notch of eight single carriers does not
remove. So both receivers' "not seen" at 587 MHz is "not seen by this detector inside an occupied channel". Choosing
587 MHz for a detection test was a mistake of mine. Deviation: the registered gain check named the strongest carrier in
band, and inside ch33 there is none; in-band mean power was used (+10.3 dB).

## 3. At an empty tune, 611 MHz: both receivers see it, the Mini only at higher gain

611 MHz is the centre of ch37 (608 to 614 MHz), reserved in the US for radio astronomy with no TV allocation (Survey's
choice, by rule; no earlier measurement vouched for it). Looked at once: 24 dB quieter in band than 587 MHz.

| receiver | gains | comb |
|---|---|---|
| X310 | 26.5 dB | **SEEN**, margin +12.7 dB |
| Mini | 5/5/5 | not seen (every spacing within 1.1 dB) |
| Mini | 10/10/10 | **SEEN**, +10.4 dB (converter peak 0.027 of full scale) |
| Mini | 14/15/10 | **SEEN**, +11.9 dB (converter peak 0.081) |

Two departures, stated:
- The registered linearity check on the X310 (in-band mean power +10 ± 1.5 dB) **failed**, at +8.5 dB. In an empty band
  that power is mostly the receiver's own noise after its gain stage, which does not rise with gain; that reason is post
  hoc. The 40 strongest bins (the comb's lines and the line below) rose 9.94 dB, sd 0.25.
- At the X310's lower gain (16.5 dB) the comb is as plain (margin +12.7 dB), but 8, 16 and 32 kHz tie for best, so by
  the letter of the rule it is "not seen" there. Scored at 26.5 dB, as registered.

**An unidentified line at exactly 610.000 MHz,** about 33 dB over the median, on a multiple of 10 MHz and not on the
comb's grid. A harmonic of a reference: the lab's or the X310's own. Unidentified. A 10 MHz lab carrier has fooled this
project before, and a line like this would sit on top of any UHF comb test near it.

## Not tested

The Mini at 587 MHz at higher gain; any empty tune other than 611 MHz; the Mini's sample-rate and tune error against
the comb; timing of any kind; a dongle on the same leg; anything at gains other than those named.
