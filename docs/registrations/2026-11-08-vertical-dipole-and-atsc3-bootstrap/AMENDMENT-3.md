# AMENDMENT-3 to REGISTRATION ce3442c8 — a second, stronger control for Part 4 (registered before any data)
RF13 is a low-power station (LPD, ~26 dB pilot at 9.16 Hz RBW on this dipole, 10-29), so a wideband plateau test may not
see it even with RF12 present, which would void Part 4 on the control rather than on RF12. Add RF10 (DTS, 30 kW, pilot
35–40 dB on 10-29) as a second control.
- Add tunes 193, 195, 197 MHz (RF10, 192–198), same capture and statistic; the floor spans are then taken over
  192–216 MHz.
- C1 becomes: RF10's L ≥ 3 dB OR RF13's L ≥ 3 dB, reported separately. If NEITHER, Part 4 is VOID.
- V5 and V6 unchanged. Additionally scored: (V7) RF12's L is at least RF13's L (a full-power transmitter on the same
  antenna should not read below a low-power one).
