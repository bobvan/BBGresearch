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

## What to expect, and what must be recorded (the lead's review, 2026-12-12; all [D])

1. **The slips are the i210's edge sawtooth by another route.** Edges sit on a 5 ns grid (8 ns on the i210, 3.2 or
   6.4 ns on the i226). Each slip is a phase step of 2π·f_RF·5 ns, and slipping every M-th period puts PM sidebands at
   f_comb/M (4 kHz at M = 8, the same kHz region as the i210's f_m at tens of ppm). So the claim to test is **"a 5 ns
   grid, crossover (f_RF × tick = 0.5) at 100 MHz", not "clean"**. The first RF test reads the sideband ladder by
   ORDER at two tunes (the 2026-09-26 method), and **never judges it at a multiple of 200 MHz**, where a slip is a
   whole number of RF cycles and invisible.
2. **Steering resolution, and the slip schedule.** At fixed M the rate step is 1/(6250·M), which is coarse; ppb-level
   control means a time-varying M fed from Linux. **The slip schedule must be deterministic or LOGGED (the period
   index of every slip):** a capture that straddles a slip carries a 5 ns step in comb time, and an unlogged schedule
   is the unrecorded-operating-point trap. The loader as written does not log; add that before any steered capture.
3. **The PPS is counted from the comb**, so its interval moves with the slips (selftest check 5) and the comb-to-PPS
   relationship is preserved by construction. The Pi's Ethernet PHC (`gem-ptp-timer`) has **no EXTTS, no PEROUT and
   no pins** [M, LonSky], so discipline can only be closed through a GNSS receiver's time mark of the PIO PPS, as the
   first test does.
4. **One crystal, two clocks.** The PIO clock (`clk_sys`, 200 MHz) and the Ethernet timestamp clock (`clk_eth_tsu`,
   50 MHz) both come from the one 50 MHz crystal [M, LonSky's clock tree]. That buys one rate estimate serving both.
   It does not buy a common correction: the PIO slips and the PHC's frequency adjustment are applied separately, and
   the time offset between the two is not observable in hardware.
5. **Before arming, check the pins yourself:** `pinctrl get <comb-pin>,<pps-pin>` must show both as inputs with
   nothing else driving them. The loader does NOT check this (whether piolib can read a pin's current function is not
   known to me), so it cannot refuse a pin another driver is using.

**First test at FoB0** (a spare Pi 5, nothing else on the two pins): build, run free-running, put the PPS pin on a
GNSS receiver's EXTINT through a suitable level (3.3 V CMOS) and read UBX-TIM-TM2: the per-second scatter is the PPS
jitter plus the crystal; the drift is the crystal's offset, which sets M. Then the comb pin through a pad into a
receiver for the harmonic fit. Then `--slip` with M from the measured offset, and the same two reads.
RULE 1 and RULE 2 apply as to any watermark: prove it from the RF, record the mode, N, M and pins with every capture.
