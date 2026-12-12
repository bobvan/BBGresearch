# A watermark from the Pi 5's own PIO (experiment for FoB0)

**Status: designed and simulated, never run on hardware (Hardy, 2026-12-12).** Bob's question: can a Raspberry Pi 5
generate the PPS and comb itself, with fine frequency control, without an i210?

- `piowm.py`: the two state-machine programs, a cycle-exact simulator, `--selftest` (6 checks) and `--emit-header`.
  Touches no hardware.
- `piowm_load.c`: the loader for a Pi 5 (piolib). **Untested, not yet compiled**; refuses to act without `--arm`.
- What the simulation proves [D]: a 32,000 Hz comb at exactly 50 % duty on the 200 MHz PIO clock (5 ns grid); a PPS
  counted from the comb (32,000 periods), rising 20 ns after a comb rising edge; a slip of one 5 ns cycle every M-th
  period in either direction (1/(6250·M): 20 ppm at M = 8, 160 ppm at most); M changeable on the fly; 25 of the 32
  instructions used.
- What only hardware can show [A]: that the RP1's PIO behaves as the simulator assumes (clkdiv 1 = 200 MHz, the
  two-cycle input synchroniser, FIFO writes from Linux arriving without disturbing timing); the edge jitter of a GPIO
  pin; how far up in frequency the comb reaches; whether the host can feed M values fast enough for fine control.
- The first pulse after start is a transient, one comb period short: discard it.

**First test at FoB0** (a spare Pi 5, nothing else on the two pins): build, run free-running, put the PPS pin on a
GNSS receiver's EXTINT through a suitable level (3.3 V CMOS) and read UBX-TIM-TM2: the per-second scatter is the PPS
jitter plus the crystal; the drift is the crystal's offset, which sets M. Then the comb pin through a pad into a
receiver for the harmonic fit. Then `--slip` with M from the measured offset, and the same two reads.
RULE 1 and RULE 2 apply as to any watermark: prove it from the RF, record the mode, N, M and pins with every capture.
