# tools/remote_gnss: the London remote-GNSS test scripts, as run (2026-12-10 to 12)

Result and conditions: `docs/measurements/2026-12-12-london-remote-gnss-steering-a-clock-from-another-sites-dab-observations.md`.
As run, byte for byte, except one comment in `remotekf.py` redacted (it quoted a withheld between-site timing value).
These are TEST scripts for one host (TimeHat: PHC `/dev/ptp0`, paths under `/home/bob`), kept so the result can be audited.
They are not bbgld. They steer by frequency only, never step the PHC, never touch the pins.

- `remotekf.py`: the loop. A two-state Kalman filter (phase, natural rate) on the clock being steered; reads paired
  observations from a CSV, logs every TIM-TM2 edge as truth without applying it. `--selftest` covers the sign, an
  outlier, the re-open rule (a different signal must agree; the same one twice must not) and three rate scenarios.
  `DRY=1` reads and computes and sets nothing. **Run only with the GNSS servo stopped.**
- `seqrun2.sh`: baseline (until settled, on evidence) -> free run -> baseline -> steered -> baseline, writing the phase
  to `phase.txt` at each boundary. Run detached, as root.
- `holdtest.py`: the free run: sets the frequency once, logs TIM-TM2.
- `kfreplay2.py`: closed-loop replay of a steered run on its own truth and observation errors, with the real latency.

Needs `tools/tm2servo.py` (Phc, tm2_stream). The pairing of DAB captures (`obs_pair2.py`, `dab_pps`) is Survey's.
