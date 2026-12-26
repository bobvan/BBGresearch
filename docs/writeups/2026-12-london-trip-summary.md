# London, December 2026: what we did and what we found

**The lead, 2026-12-14, for Bob. A summary of the record, not a new result.** Each item names its page or says where it
still lives only in working notes. Marks: **[M]** measured, **[D]** derived. Everything here is preliminary: one week, two
sites, consumer receivers. Sites are named FiL0 (a rooftop, where the node LonSky stays) and FiL1 (indoors, where
TimeHat observed for the week); their locations are not published.

## In one paragraph

We took two BBG clocks to London, left one running on a roof, surveyed what a European city offers for time transfer,
and ran the project's first **network-GNSS** test: a clock with its GNSS withheld was steered for 8.25 hours using only
broadcast observations shared with the other site, and held 0.63 µs rms while the same clock, coasting, drifted 28 µs in
an hour. Digital radio (DAB) turned out to be the best signal we have measured anywhere: every multiplex heard is within
2 ppb of GPS in carrier, and two-site observations agree with GNSS truth to about 100 ns per capture on consumer
receivers (a $40 dongle at one site, an Airspy R2 at the other). In timing the multiplexes are not all alike: at each
site one wanders or switches between two states, and it is a different one at each site.

## 1. A node that stays: LonSky at FiL0

- **Built, fixed and installed** [M]: a Pi 5 with an i210, the V1 watermark board, two RTL-SDR dongles, an RSPduo, an LF
  rod and a u-blox F9P, on PoE in a weatherproof box. Four faults were found and fixed on site (the PPS wire twice,
  the GNSS pulse wire, a GNSS antenna connector, two swapped receivers with a pad missing), all mechanical, all from
  transport or boxing; the PCIe ribbon was reseated as a precaution. The watermark was then proven from the RF on every line (`watermark-v1-build-sheet.md`,
  `london-kit-checklist.md`).
- **Power is adequate** [M]: 4.89 to 4.94 V at the Pi under the roof plan and the worst-case load, no throttling and
  no USB over-current (the injector's rating is by plan, not read from the host).
- **It restarts itself**: a boot supervisor waits for network time, sets the PHC, disciplines it from the GNSS pulse and
  establishes the comb and PPS. Every boot is a new comb epoch, and with no GNSS fix there is no pulse and so no
  watermark. A deliberate USB power cycle (12-10) showed it can recover a stuck receiver remotely: all devices
  returned, the supervisor neither stepped nor re-established, the comb and PPS were found at their usual levels in
  the next captures, and two side effects were found (the servo follows the receiver's first
  pulses after power-up, a few µs for 13 s; the GNSS serial port returns in the wrong mode).
- **Settled on site:** the rod passed its linearity step (10 to 32 kΩ: −9.7 and +9.6 dB against 10.1 expected); the
  MF line needs no extra pad (its peak, 0.73 of full scale day and night, is the comb's).
- **Still open:** no automatic start for the survey captures, no watchdog, no automatic recovery if the card drops off
  its bus, no sensor for the enclosure's air temperature (CPU temperature is logged), and no record here of how the
  hole drilled for the rod's lead was sealed. Monitoring is being arranged.

## 2. What the instruments taught us

- **The i226 is not an i210** [M]: its comb edges sit on a 3.2 or 6.4 ns grid, not 8 ns, so no i210 comb figure carries
  over (`2026-12-08-timehat-i226-comb-edges-on-a-3p2-or-6p4ns-grid.md`). 32 kHz remains the right comb rate
  (`comb-frequency-choice.md`).
- **Hardware that fails quietly** [M]: TimeHat's network card dropped off PCIe three times; an RSPduo tuner went 35 dB
  deaf for about 34 hours with no error (taking that feed's PPS with it): a stuck state, not damage, cleared only by a
  USB replug and a driver-service restart.
  Each is now a requirement or a monitoring item (`rev-a-requirements-hat.md`, H-PWR-8).
- **The V1 board's PPS bus has a weak falling edge** [M], harmless for rising-edge timing, open for the next revision.
- **The rod belongs outside the box** [M]: on the roof, inside the box, it lost 15 to 25 dB of signal-to-noise;
  moving it outside lowered the LF floors 15 to 24 dB, and a further 13 to 15 dB came when a ferrite was fitted to the
  PoE lead and the PPS lead reconnected in one visit, so that step cannot be credited to either alone (Survey's
  figures; an earlier indoor read with the rod 35 cm from the Pi showed the floor up 25 to 38 dB). A roof interferer at 48 to 51 and 77 to 85 kHz remains.

## 3. The survey: what London offers

| signal | finding | status |
|---|---|---|
| **DAB carrier and clock** | all seven multiplexes heard are within 2.0 ppb of GPS in carrier (mean +0.02, sd 0.98 ppb) and within 8.5 ppb in symbol clock, one capture excepted [M] | page, 12-10 |
| **DAB timing, two sites** | pair observations agree with GNSS truth to about 100 ns per capture once the PPS edge is timed to a fraction of a sample (before that fix: 1.8 µs, our own error; the 100 ns still includes about 28 ns of a float rounding found 12-14) [M]; the transmitter identifiers decode at both sites; one multiplex is two-state and one wanders | page, 12-12; identifiers in notes |
| **DAB timing, one site** | at FiL0 against its own GNSS, four multiplexes hold 25 to 47 ns (robust sd, n = 138 each), TDEV 14 to 19 ns at 4 h; an UPPER BOUND: the timing carried a 238 ns float rounding of the Unix time, found and fixed 12-14; a fifth wanders (about 500 ns) and a sixth is two-state [M, Survey] | notes only |
| **DVB-T** | per-symbol timing 0.6 to 0.8 ns at FiL1 [M]; at FiL0 three multiplexes track GPS (85 to 108 ns hourly as first computed, but that figure is dominated by the same float rounding; the first corrected capture agrees within itself to a few ns, n = 1, and the hourly figure is being re-measured) and **three do not**: they drift smoothly on free-running references (3.0e-8, 1.8e-7, 4.6e-8), carrier and symbol clock together [M, Survey] | page, 12-08; the rest notes only |
| **LF time signals** | at FiL0, per night over five nights, MSF decodes in 93 to 96 of 96 captures and the French 162 kHz station in 96 of 96; DCF77's time code rarely decodes there (1 to 3 of 96; a roof interferer sits beside it) though its phase code is detected in some captures; FiL1 was the reverse (DCF77 74 to 83, MSF 18 to 25 of 96) [M, Survey] | first-look page 12-07; the rest notes only |
| **eLoran (Anthorn)** | detected at both sites; arrivals tens of µs earlier than distance predicts, alike at both; carrier timing between the sites: 714 ns per pair (circular sd modulo the 5 µs carrier period, 63 pairs over 25 h, unstitched); 241 ns on one favourable evening when 17 pairs could be stitched [M, Survey] | notes and a slide only |

The contrast with Chicago is the survey's headline: there, TV pilots spread over hundreds of ppb with two stations near
zero; in London every DAB multiplex sits within 2 ppb of zero, as a single-frequency network's need for common
timing would explain [D]. Half the DVB-T multiplexes do not share that discipline.

## 4. Network GNSS: the main experiment

**Page:** `2026-12-12-london-remote-gnss-steering-a-clock-from-another-sites-dab-observations.md` (reviewed by Survey and
Caleb), tools in `tools/remote_gnss/`.

- **Design:** TimeHat's GNSS servo was stopped; its own GNSS time mark was logged every second as truth and never
  applied. A filter on TimeHat steered its clock from DAB observations paired with LonSky's, exchanged directly between
  the two Pis.
- **Result** [M]: 0.63 µs rms for 8.25 h (−3.7 to +1.1 µs), against 12.4 µs rms and a 28 µs end offset in the one-hour
  free run before. Had it coasted through that night at its hand-over frequency it would have ended about 192 µs off [D].
- **It was not easy**: the clock sat beside a radiator, and its crystal's rate ran in a 3.3-hour sawtooth between 19 and
  38 ppb with two falls of about 15 ppb in 20 minutes.
- **How we got there** (five runs in three days): the first night's loop was too slow (9.2 µs); the first daytime run did
  *worse* than coasting; then the observation error was traced to our own capture method and fixed, and five mistakes in
  the loop were found by replaying each run on its own data.
- **What it is not:** the biases were learned from the clock's own GNSS before the loss, so this is a **holdover aid**,
  not yet time transfer to a clock that never had GNSS. GNSS was withheld, not lost. One crystal, one site pair, DAB only.

## 5. What it changes

- **For the papers and talks:** London adds a second city and a second kind of network to the survey; DAB at zero
  beside Chicago's spread is a one-slide result, and the network-GNSS night is the first end-to-end demonstration of the
  charter's central class.
- **For the hardware:** a steadier oscillator is now the measured limit of remote steering; quiet failures need
  detection per receiver; the Pi 5's own I/O block and a clock generator with several comb outputs are both on the FoB0
  list (`watermark-experiments-beyond-the-i210.md`, in review; `tools/pio_watermark/`).
- **For the software:** arm biases must be tracked while GNSS is up and frozen at its loss; late observations must be
  carried forward; a rejection must not lock the filter out or be re-opened by the signal that caused it.

## 6. Owed

- Measurement pages for: the two-site eLoran result, the single-site DAB and DVB-T series, the LF overnight decodes,
  and the two-site DAB identification.
- The test of what makes one DAB multiplex two-state (the identifiers are archived).
- LonSky's resilience work and its monitoring.
- Data: the paired raw behind the network-GNSS result is archived with checksums; the LF, DVB-T and FM pairs are on
  storage that is not backed up.
