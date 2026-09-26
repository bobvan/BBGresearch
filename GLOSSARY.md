# GLOSSARY — BBGresearch (shared across the hive)

**Required reading at the start of every session, and the place a new term goes the moment
it is defined.** What makes a hive a hive is a shared vocabulary as much as a shared repo:
a term decided in one session is a change to what every other session writes, so define it
here and send a change notice (see CLAUDE.md). One line per term; put the reasoning in
`docs/design/` and link it.

## The technique

- **Timing watermark** — the composite of everything injected into the antenna-to-SDR
  path so a signal's arrival can be timestamped later: comb + PPS + any filtering or
  dynamic attenuation the injector applies. *"We inject a timing watermark and recover it
  to timestamp when a signal arrived."* Decided 2026-09-24; "fingerprint" rejected because
  a fingerprint is intrinsic and ours is added, and "RF fingerprinting" already means
  transmitter identification by impairment. `docs/design/timing-watermark-term.md`.
- **Comb** — the fine-phase/frequency component of the watermark: an RF harmonic comb of
  CW lines at exact integer multiples of a PEROUT frequency in the PHC's disciplined
  timebase, usable through UHF. **Line spacing depends on where you look.** The i210 forces
  ~50% duty; for duty `0.5 + e` the even/odd amplitude ratio at harmonic `n` is
  **`|tan(π·n·e)|`** — unbounded, and set by `n·e`, not by `e` alone. Our duty error is
  ~15 ppm, so: at **HF** (n ≈ 300 at 10 MHz) the evens are ~37 dB down and *undetectable* —
  a 32 kHz grid search finds nothing at the even positions and latches onto PM sidebands,
  so **fit at 2× PEROUT** (measured 2026-09-22: 72 lines at 64 kHz, 0.034 Hz residual; the
  32 kHz fit failed at 9737 Hz). At **VHF/UHF** (n ≈ 3500–17,000) the evens are within
  ~16 to ~1 dB of the odds — **fit at PEROUT** (measured 2026-09-16: 32.000 kHz spacing by
  cepstrum at 521/545 MHz, no 64 kHz term, odd−even +1.1 dB). An earlier version of this
  entry stated 2× unconditionally; Survey caught it within hours of the glossary becoming
  required reading. `even-harmonic-method-prohibited`.
  **The duty error `e` is a function of the PHC's `adj`** (d(duty)/d(adj) = 0.5002), but both
  PEROUT edges truncate onto the same SYSTIM ticks and their errors cancel (mean −0.001 ppm,
  per-period sd ~50–65 ppm — 47.8 normalised by the actual next-rise interval, 65.2 by
  nominal T; same conclusion), so a steady ~15 ppm is a real i210 edge asymmetry, not
  quantisation — record it *with the `adj` it was measured at*. Its only discontinuity in
  range is at **adj = +64.0 ppm, which IS the `combnull` null**: one hazard, two detectors
  (Caleb, 2026-09-24). A zero-mean per-period jitter puts a PEDESTAL (mid-grid) and no line; a fixed
  asymmetry puts a LINE (on-grid) — so `on_and_mid` separates them, and the even/odd ratio
  is flat in integration time for a fixed asymmetry but falls ~3 dB per doubling for jitter.
- **PPS** — the one-pulse-per-second component of the watermark, from the same clock as the
  comb; resolves the ambiguity cell the comb alone leaves open.
- **Injector** — the hardware that applies the watermark to the antenna path.
- **Watermark chain** — comb generation + injection network + pads + combiners: the second
  *instrument* in every provenance record. (The first is the receiver. They are separable
  but their effects combine; log both.)
- **Comb slope / comb intercept** — the two parameters of the comb-line fit. *Slope* = the
  receiver's sampling-clock ratio. *Intercept* = where the DDC/LO actually landed.
  **Both are required to correct an external carrier**; a scale-only correction leaves the
  intercept in the result (this was the +280 ppb of 2026-09-21/22).
- **On-line / off-line tune** — a tune whose band centre sits exactly on a comb line
  (0.000 of a spacing) versus one that does not. Never tune to 0.500 of a spacing: the fit
  locks onto the midpoints (half-spacing degeneracy).
- **Change notice** — a `SendMessage` to every live peer plus an update to the affected
  state document, for any change to shared lab state that outlives a lock. Measured at
  send time, never carried forward. CLAUDE.md, "Change notices".

## The bench

- **PHC** — PTP Hardware Clock; here the Intel i210's, disciplined by `ts2phc` from the
  GNSS PPS, and the source of both watermark components via its SDPs.
- **SDP / PEROUT / EXTTS** — the i210's Software-Definable Pins. PEROUT = periodic output
  (SDP0 PPS, SDP1 comb); EXTTS = external timestamp input (SDP2, GNSS PPS in).
  A PEROUT period cannot be read back: arm it, then **prove it from the RF**.
- **Direct sampling** — RTL-SDR mode that bypasses the tuner and feeds RF straight to one
  of the RTL2832's two ADC inputs (the I or Q *branch*). Required below the tuner's
  ~24 MHz floor. **Only the Q branch (`direct=2`) is wired on the RTL-SDR Blog units**
  (the I branch reads its own empty-spectrum control); there is no gain control in this
  mode — the pad is the only lever. ⚠ **Not a property of the mode but of the board:** a
  stock NooElec R820T has *neither* branch wired — the ADC inputs ship floating — so it is
  tuner-mode only and cannot do HF at all. Verify per board, never per class.
- **DDC** — digital downconverter. On the RTL2832 a **22-bit** register loaded by integer
  division, so the tune truncates onto a grid of `f_xtal / 2²²` — 6.866 Hz at 28.8 MHz: a
  residual constant in hertz and therefore band-dependent in ppb (148 at 10.3 MHz, 2441 at
  2.5 MHz, 15 ppm at 60 kHz). **Read the crystal, never assume it** (`rtlsdr_get_xtal_freq`):
  a 28.0 MHz board's grid differs by 3.8 Hz, which is larger than the effect being measured.
- **radiolock / the registry** — one holder per radio, enforced by flock; the registry
  (`tools/radios.json`) is *vocabulary, not presence* — `FREE` means unheld, not present.
  Device names derive from the serial (`rtl-<serial>`), never from the USB index: **an index
  is a position, a serial is an identity, and a vendor-default serial (`00000001`) is
  neither** — two stock dongles would derive one lock name, so `radiolock` refuses shared
  serials and names the fix (`rtl_eeprom -s`). (Caleb, 2026-09-24.)
- **Operating envelope** — the region of gain/level/rate settings inside which a receiver's
  characterisation is valid. `prerun` should assert it; **ADC peak < 0.4** is the RSPduo's.

## The domain

- **BBG** — Broadcast · Backup · GNSS: using terrestrial broadcast transmitters to back up
  GNSS, especially for timing.
- **GNSS** — Global Navigation Satellite System: GPS, Galileo, GLONASS, BeiDou and regional
  systems. Positioning plus precise time.
- **PNT** — Positioning, Navigation, and Timing: the three services a backup must (partly)
  replace. Timing is the hardest to replace cheaply.
- **BPS** — Broadcast Positioning System: the NAB-led effort to carry UTC-traceable timing
  (and positioning) over ATSC 3.0 as a GPS backup.
- **ATSC 3.0** — "NextGen TV", the IP-based digital terrestrial TV standard BPS rides on.
- **eLoran** — enhanced Loran-C, ~100 kHz terrestrial PNT: the established backup benchmark.
- **SoOP** — Signals of Opportunity: PNT from signals not designed for it (DTV, FM,
  cellular, LEO). The technique behind "reuse broadcast transmitters."
- **UTC / TAI / GPS time** — UTC is the traceability target; TAI and GPS time differ from
  it by leap-second offsets (PHC − REALTIME should read +37 s).
- **Holdover** — how long a local clock keeps time within spec after its reference is
  lost; a backup's job is to extend or replace it.
- **Jamming / spoofing** — the GNSS-denial threats a backup exists to survive.
- **WWVB / DCF77 / MSF** — LF time-signal stations (60 / 77.5 / 60 kHz). **WWV** — HF
  time-signal station (2.5/5/10/15/20/25 MHz), caesium-referenced: our external truth.
- **EO 13905** — the 2020 US Executive Order on responsible PNT use (policy driver).
- **Time-source tiers** — DECIDED (Bob, 2026-09-24): use the **PTP `clockClass` tiers**, not
  stratum. Stratum numbers a hierarchy in which accuracy is *necessarily lost* moving down
  the tree; the BBG tiers describe the **provenance** of the time reference, not its
  accuracy — and provenance and accuracy are independent here, e.g. **remote holdover can be
  more accurate than local holdover**. The four: local GNSS, remote GNSS, remote holdover,
  local holdover (`bbg-clock-definition`, and the PTP traceability mapping).
