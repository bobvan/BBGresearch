# WWV at 10 MHz identified by its tones, and its carrier on the comb's scale: +0.16 Hz in the morning, 0.00 Hz at midday

**2026-11-19 13:19–19:02Z · Caleb (captures and scoring), the lead (bench state and orchestration), Bob (antenna and
bench), Survey (a separately registered tick measurement on the same captures) · MEASURED, under rules frozen and
hashed before the data.** Follows the [retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md) of FoB0's September
"WWV 10 MHz". This page claims nothing about September.

## Conditions

- **Antenna:** P-LOOP (Chameleon CHA P-LOOP 2.0, an electrically small tuned HF loop, high Q), indoors in a second
  bedroom at FoB0, **peaked for 10 MHz** (Bob), untouched from about 13:15Z to 19:04Z. The room's lights (a CFL and an
  LED on a dimmer below full brightness) were on until about 13:35Z and off after (Bob's statement).
- **Path to the receiver:** the loop on the side port of the SMA tee in MadHat's test leg (in place of the generator's
  cable); MadHat's watermark → split W → test leg → 6 dB → tee → resistive two-way → 6 dB → **RSPduo, Tuner 1 50 Ω**.
  IFGR 40 all day, 2.0 MS/s, tune 10.3007 MHz. The two-way's other output goes through 3 dB to the X310's BasicRX A,
  powered and unused; that load is part of the leg. The leg has a marginal joint: comb line 313 read −53.7 to −53.9 dBFS in
  the morning and −47.6 to −49.4 dBFS at midday with nothing touched. Peak 0.23 to 0.25 of full scale in the morning,
  0.47 to 0.49 at midday; clip fraction zero in every capture.
- **Watermark:** 32 kHz comb and 1 Hz from MadHat's PHC under bbgld, LOCKED since 03:58:06Z, pins `2 0` / `2 1`. All
  frequencies below are **on the comb's scale**, taken in each capture from comb lines 311 and 313.
- **Laboratory 10 MHz sources ON** (M600 with its outputs terminated, GNSSDO+ and its distribution amplifier); the
  Geppetto chain off. The X310 was powered and not used.
  ⚠ **CORRECTED 2026-11-20 (the lead's read-back of 23:38–23:53Z; the error was in the lead's state notices, which
  carried "GNSSDO+ and its distribution amplifier" forward from Bob's "everything powered back on" of 11-19 03:47Z
  without reading it).** The true condition for every set on this page, and for the 15 MHz, 5 MHz and night sets of
  the same campaign, is: "GNSSDO+ powered but not distributed; its distribution amplifier powered and free-running on its own oscillator; M600 on with its outputs terminated; Geppetto chain off; X310 powered, without the GNSSDO+'s reference or PPS (the amplifier's own 10 MHz may have been on its REF input), not opened". The GNSSDO+'s 10 MHz output kept its terminator and its PPS output its 30 dB pad
  until about 23:47Z on 11-20; MadHat's SDP2 saw no GNSSDO+ PPS edge from 11-19 00:07Z until then. Bob adds that this
  amplifier, with no input, supplies its own 10 MHz on its outputs. **No result on this page changes**: the carrier is
  the midpoint of WWV's tone sidebands, and the comb's scale comes from MadHat's own GNSS receiver. What changes is the
  reading of two lines in *Also seen*: the line at exactly 10 MHz in these captures was the M600's alone; and the
  wandering line is NOT identified: it was present with the amplifier free-running and rose 13 dB when the GNSSDO+ was
  reconnected, which does not fit its being the amplifier's own oscillator (the lead, 11-20 23:39 to 23:53Z: with
  terminators on, nothing at 0.00 Hz above −112 dBFS and the wanderer at +44 Hz, −88.5 dBFS; reconnected, 0.00 Hz at
  −85.3 dBFS and the wanderer at +42 Hz, −75 dBFS, with a companion 120 Hz above it). "Free-running on its own
  oscillator" is Bob's statement about that amplifier; nobody measured it. On 11-19 the X310 was also powered off from
  about 03:13Z to 03:47Z, before the first WWV set on this page.
- **Tool:** `wmcap` with its memory guard (feature/wmcap fd0ebd3). **Data, rules, scripts and scores:**
  `~/bbg-archive/calibration-paper-sources/10mhz-hunt-20261118/` on gt (`CONDITIONS_wwv_20261119.md`).

## What was fixed before the data

| file | sha256 (first 8) | frozen at |
|---|---|---|
| `PREREGISTERED_wwv_identity_v2.md` — the identity rule | 50a7c03f | 02:45Z |
| `score_wwv_identity_v2.py` — its scorer | 1100685c | 02:45Z |
| `PREREGISTERED_wwv_carrier_series.md` — the carrier series | 3c71a8bc | 13:00Z |
| `series_wwv_carrier.py` — its scorer | 802b338b | 13:00Z |
| `PREDICTION_midday_series.md` — how the midday mean would be read | adab1edd | 15:01Z |

Tone schedule: NIST, *WWV and WWVH Digital Time Code and Broadcast Format* (page dated 2024-09-03): a table by minute,
not an even/odd rule; WWV has no tone in minutes 0, 8–10, 18, 29–30, 43–51 and 59. That tones occupy seconds 0 to 45 of
a minute was taken from memory of NIST SP 432 and is borne out by every capture here.

**The identity rule in brief.** On a 35 s capture: a second carrier must be *resolved* from the line at exactly 10 MHz
(up to three candidates are tried, and that is three chances); about each, the tone NIST schedules for WWV in that
minute must be present on **both** sides (5 dB over a control at ±550/±650 Hz) in at least 70 % of the 2.5 s pieces
within seconds 2.5 to 45, and no pair in more than 10 % of the pieces within 47.5 to 60. An independent tick test folds
1000 Hz power at one second by the host's clock and needs 8 robust sigma. "WWV identified" = the tone test passes.
The tone test identifies WWV *in the capture*; it does not say which of several carriers within 1 Hz is WWV's.
**The series in brief.** On a 9 s capture inside seconds 1 to 45: the scheduled tone's two sidebands, each 8 dB over its
floor; their **midpoint is WWV's carrier**, whatever else sits near 10 MHz.

## Identity: WWV identified in the morning and at midday

| epoch | captures | tone test | tick test (mine) |
|---|---|---|---|
| morning, 13:19:33–13:25:08Z, minutes 19–24 (600, 500, 600, 500, 600, 500 Hz) | 6 | **PASS 6 of 6**: scheduled pair in 100 % of on-pieces, none in any off-piece | FAIL 6 of 6 (7.6, 4.1, 1.9, 2.9, 4.3, 6.4 σ) |
| midday, 18:10:23–18:15:58Z, minutes 10–15 (none, 600, 500, 600, 500, 600 Hz) | 6 | **PASS 5 of 5 testable** (100, 100, 88, 100, 100 %; none off); minute 10 has no tone: NOT TESTABLE | PASS 1 of 6 (8.9 σ); FAIL 5 (6.7, 2.4, 3.8, 3.7, 3.5 σ) |

In the morning the strongest resolved carrier sat at +0.33 to +0.50 Hz, −59 to −74 dBFS, 13 to 30 dB above the
laboratory's line at 0.000 ± 0.007 Hz (−84 to −92 dBFS). At midday the resolved carriers were within a few tenths of a
hertz on both sides and weaker (−72 to −81 dBFS), and the line within 1/T of 10 MHz was −61 to −78 dBFS and moved by
17 dB, because WWV's own carrier was by then inside that window.

**Ticks, two registered tests, not merged.** Mine failed in the morning and passed once at midday. Survey's, registered
separately (a matched filter per second, placed by the watermark's pulse found in the same samples), was **VALID in the
morning** (122 of 192 seconds detected, false-alarm control 5.2 %, the omitted second 59 undetected in 6 of 6; arrival
against the watermark's pulse scattering 0.13 ms per tick (robust; a few false detections put the standard deviation at
6.8 ms)) and **NOT VALID at midday** (24 % detected). Her account of
the difference: my fold is placed by the host's clock, hers by the pulse in the samples. Her record is hers to publish.

## The carrier on the comb's scale

| series | captures | used | mean | sd | range |
|---|---|---|---|---|---|
| morning, 14:14:09–14:58:09Z | 45 | 32 | **+0.160 Hz** | 0.106 Hz | −0.014 to +0.479 Hz |
| midday, 18:21:09–19:02:09Z | 42 | 28 | **+0.003 Hz** | 0.044 Hz | −0.083 to +0.097 Hz |

Not used, and for no other reason: minutes in which WWV has no tone (12 and 13), and one capture in each series
(14:52Z, 18:52Z) where a sideband was under 8 dB over its floor. The line found at the midpoint was −51 to −78 dBFS and
faded by 20 dB within minutes; the sidebands were 28 to 47 dB over their floors.

**The midday mean, read by the rule written at 15:01Z.** Standard errors are taken as sd / √(n/3), because successive
minutes are not independent: 0.032 Hz for the morning, 0.014 Hz for midday, 0.035 Hz combined. The rule: "DOPPLER" if
the midday mean is under +0.080 Hz and lies more than twice the combined error below the morning's; "STAYS" if within
twice that of the morning's. The midday mean is +0.003 Hz and 0.158 Hz below the morning's, against 0.070 Hz:
**"DOPPLER".** The morning's +0.16 Hz was the path shortening after sunrise; at midday it was gone, and the scatter fell
by more than half with it.

**What this supports.** WWV's 10 MHz carrier, identified by its tones in the same captures, read
**+0.003 ± 0.014 Hz from nominal on the comb's scale at midday: +0.3 ± 1.4 parts per billion**, through a mid-priced
receiver with no reference input, the watermark's scale being its only link to GNSS. **What is checked against what:**
the comb's scale is MadHat's network-card clock steered to GNSS by bbgld, so the figure is WWV, which is UTC(NIST) as
its transmitter realizes it, against GNSS as carried through our own steering, comb and receiver correction. It is a
check of that chain; it says nothing new about GNSS or about NIST.
**Its limits.** One midday, one path, 41 minutes. The midday Doppler's own mean is small and not known to be zero, so
this does not show the scale right to better than that. The scatter is Doppler plus measurement noise, not separated.

## What it does not say, and two coincidences

- **Nothing about September.** The morning mean, +0.16 Hz, is the number September's strong carrier read (+0.15 Hz by
  day on two dongles, +0.17 Hz in the RSPduo's night raw). It cuts both ways and is not leaned on: September's carrier
  was steady to 0.05 Hz with no fading for hours, which a skywave carrier is not (0.11 Hz of scatter and 20 dB fades in
  minutes here); and a real WWV at midday reads 0.00, where September's daytime captures read +0.15 Hz steadily. So
  September's offset was not a midday WWV's, and it remains unexplained.
- **The morning of 2026-11-17** (the lead): the near-nominal line on this leg, then with no antenna of its own, read
  +0.2 Hz from 16:05 to 17:31Z and 0.00 after, with nothing touched. By today's result that is what a WWV carrier
  leaking into the leg would do as its Doppler fell. Not shown.

## Faults in the day's runs, mine

1. **The first series (13:26:59–14:10:59Z, 45 clean captures) is not usable: 0 of 45.** Every capture began at second
   59.6 and ran into the next minute; the frozen scorer requires a capture within seconds 1 to 45 and rejected them all.
   `wmcap` centres a capture on its target second, so a 9 s capture starts 2.6 s after launch where a 35 s one started
   12 s after; I launched on the wrong model. The scorer was not edited. The raw is kept (`wwv_series_1`).
2. **The midday identity epoch ran a minute early and ten seconds early within the minute.** The scheduler released at
   18:10:05Z and took the next second-21.5; and with the receiver just used the stream began 1.6 s after launch, not
   12 s. So the six captures are minutes 10 to 15 and run from second 23.15 to 58.15: one falls in a silent minute and
   none holds second 59. Survey used second 29 instead, under an amendment filed before she read the data.
3. **The midday series' scheduled job never launched** (not traced). It was started by hand at 18:20:06.5Z with 43
   repetitions; the first was not clean and has no data.
4. In the morning identity epoch the streams began at second 33, not 23 as I had told the lead; the rule's conditions
   were met and the scorer called every capture testable.
5. The night before, three registrations took no data or failed without power, and a 100 s capture ran the host out of
   memory; those are on the retraction page.

**The lesson for a timed run on this tool:** place it from a throwaway capture taken in the same state the scored ones
will start from (receiver just used, or not), and read the first sidecar's start second before trusting the rest.

## Also seen

- One impulse through the antenna at 13:24:43.64Z: a single 1 ms excursion to 0.54 of full scale, 2.3 times the
  watermark's larger pulse edge. Cause unknown. (I first reported it as two spikes 50 ms apart; that was wrong, and
  Survey's median fold showed it.)
- **A pair at ±120 Hz about the carrier (the lead).** At 13:17Z, lights on: −83 to −86 dBFS under a carrier at −63, about
  21 dB down. At 17:56:17Z, with the lights off since about 13:35Z by Bob's word, it was still there: +120.00 and
  −119.88 Hz, −89.4 and −90.3 dBFS, about 27 dB under a carrier at −62.7. So the dimmed lights are not its only cause,
  if they are a cause at all. Not examined further; and since the M600's line has ±120 Hz sidebands of its own and lay
  within 0.25 Hz of WWV at midday, which carrier the pair belongs to is open.
- FoB1 at midday (Survey; hers to report): on a VHF dipole, "a steady 10 MHz carrier in 50 of 50 pieces over an hour, NOT
  identified; not shown to wander with FoB0's". The tones would lie under her control level there, and she says the
  two-site comparison had little power.
