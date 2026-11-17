# Three timing methods on WWV 10 MHz, simultaneously

> ⚠ **CORRECTION 2026-11-17 (Caleb): the 10 MHz carrier FoB0 took for WWV was a steady, unmodulated laboratory carrier.** **Unverified as WWV; presumed the laboratory carrier** (2026-09-11 after dark, no ticks demonstrated). The three-way comparison used the carrier as a common tone; a leak need not reach both receivers through the splitter alone, so its common-path premise is not established. Evidence and the three tiers: [2026-11-17 retraction](2026-11-17-fob0-wwv-10mhz-was-a-lab-carrier.md). The original text below is kept as written.

**2026-09-11, after dark.** The same three-way comparison as at 720 kHz, now on WWV's
10 MHz carrier, with a 32 kHz comb. Only possible after the simultaneous-capture faults were
fixed (see `docs/reference/simultaneous-capture-on-a-pi.md`) — the X310 needs 25 MS/s to
reach 10 MHz with its DDC at zero, which previously overflowed on contact.

| comparison | mean | scatter (n=16) |
|---|---|---|
| X310 comb+PPS vs X310 GPS (identical samples) | +943.6 ns | **2.9 ns** |
| RTL-SDR comb+PPS vs X310 GPS | +14.7 ns | **12.7 ns** |
| …after removing single-comb-cell steps | | **4.6 ns** |

**The X310 offset is again not a free parameter.** 23.2 output samples of DDC group delay
predicts 928 ns at 25 MS/s, plus the ~19 ns injector path, against **943.6 ns** measured.
That is a third sample rate (6.25, 12.5, 25 MS/s) agreeing with a delay determined in an
unrelated experiment.

## On the two RTL numbers

At 10 MHz the carrier period is 100 ns and one comb cell (15.625 µs) is 156.25 cycles —
**exactly a quarter period, 25 ns**. So a single-cell error is a 25 ns step, far tighter than
the 277.8 ns it was at 720 kHz. Folding the residuals onto that lattice gives **4.6 ns**
against the **7.2 ns** that pure chance would produce (uniform over a 25 ns lattice), so
unlike the earlier 720 kHz attempt at this argument, the improvement here is real — about 3 σ
below chance with n = 16.

The honest summary is therefore both numbers: **12.7 ns as measured**, with structure
consistent with occasional single-cell errors, and **4.6 ns** once those are removed. The
raw 12.7 ns is the number to quote for an unaided receiver.

Compare 720 kHz, where the raw figure was 11.1 ns and folding changed nothing. Going up in
carrier frequency buys finer phase but shrinks the cell step that the pulse must resolve
correctly — the same trade already seen between AM and VHF.
