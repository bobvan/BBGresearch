# Three timing methods on one broadcast carrier — HF/MF arm

**2026-09-11. X310 + BasicRX and RTL-SDR "BBG2" on a common splitter, 720 kHz AM carrier.**
Both receivers capture simultaneously, so the transmitter and the propagation path are
common-mode and cancel exactly; the carrier is the transfer standard between them.

Three methods:
1. **X310 + GPS** — hardware timestamps, external 10 MHz + PPS from the GPSDO
2. **X310 + comb/PPS** — the *same samples*, time taken only from what is in the RF
3. **RTL-SDR + comb/PPS** — no timestamps, no discipline, crystal −3.5 ppm

## Result 1 — the method, isolated (solid)

Methods 1 and 2 read the **same samples**, so receiver, signal, noise and DDC delay are
identical and cancel. What remains is the timing method alone.

| X310 rate | mean offset | scatter | runs |
|---|---|---|---|
| 12.5 MS/s | +1866 ns | **2.6–3.3 ns** | 3 |
| 6.25 MS/s | +3731 ns | **1.8–4.1 ns** | 4 |

**An injected comb plus a one-per-second pulse reproduces a GPS-disciplined hardware
timestamp to 2–4 ns.** The offsets are not free parameters: 23.2 output samples of DDC
group delay, measured independently, predicts 1856 ns at 12.5 MS/s and 3712 ns at
6.25 MS/s, against 1866 and 3731 measured. Both rates, to ~20 ns, from a delay determined
in an unrelated experiment.

## Result 2 — the RTL-SDR alone (solid)

Within one capture the pulse marks several one-second epochs, and the carrier's phase at
consecutive epochs must advance by a constant. Measured standalone over 6 s captures
(6 epochs): advance **−205 to −215 ns, scatter 4–30 ns**, with the carrier reproduced at
720001.093–720001.100 Hz — agreeing with the independent figure from the direct-sampling
work. The cheap receiver's own epoch→phase chain is sound at the few-tens-of-ns level.

## Result 3 — simultaneity costs the cheap receiver (solid, and a design input)

The "one capture window" requirement is not free:

- **The X310 must give up rate.** 12.5 MS/s over 220 ms overflows every time while the RTL
  streams; 25 MS/s overflows even alone. The comparison runs at 6.25 MS/s.
- **The RTL loses epoch SNR.** Edge significance falls from **74–127 σ** standalone (6 s,
  6 edges) to **23–57 σ** concurrent (4 s, 4 edges), and its within-capture one-second
  advance degrades from 4–30 ns to ±44 ns. Extending the RTL capture to 9 s restores it
  (47–87 σ, advance scatter ~8 ns).

Simultaneity buys a genuinely shared signal and costs both receivers. Worth it for a
comparison; worth knowing before designing a node around it.

## Result 4 — the cross-receiver comparison has NOT converged

| pair | mean | scatter |
|---|---|---|
| X310-comb vs X310-GPS | −444 ns | **2.4 ns** |
| RTL-comb vs X310-GPS | varies | **310–390 ns** |

At 720 kHz one carrier period is 1389 ns, so 370 ns of scatter is a large fraction of a
cycle. This is **not** a receiver limit — it is unexplained, and the following are ruled out:

- **not edge SNR** — 47–87 σ with 9 edges, and the scatter does not move
- **not per-capture machinery** — the one-second advance inside the same captures is steady
  to ~8 ns while the cross-capture answer scatters 50× worse
- **not window mismatch** — both receivers now analyse the same 100 ms of absolute time
- **not nominal-vs-measured carrier** — both demodulate at the measured frequency
- **not comb-cell hopping** — one cell step is 10 µs × 720 kHz = 278 ns, and the residuals
  are *not* quantised to it; they are spread uniformly across the period

What is left is the absolute identification of which comb epoch corresponds to the GPS
second, *across* captures. The RTL's answer also fails to track the smooth carrier drift
that both X310 methods follow, which is the signature of an epoch that moves between
captures rather than a noisy phase measurement.

**This arm is not finished and its number should not be quoted as an RTL-SDR result.**

## Four bugs found on the way, all mine

- **Fold peak taken at DEC=8**, quantising the edge to 3.33 µs — a third of the comb's
  ambiguity.
- **The edge from the first fold period, not the one at T.** `_stack` folds every period
  onto the first, so the carrier was analysed a second or two from the X310's window; at
  +1.1 Hz offset that randomises the phase completely. Worth 346 ns of pure artefact.
- **Refine window ±3 µs** (7 samples) with significance computed against a profile the peak
  itself dominates — giving a meaningless "4 σ".
- **A vacuous diagnostic**: printing `A + B·f_bb − CARR` with `f_bb = (CARR−A)/B` inverts its
  own formula and always prints zero.

## Also seen

In the last run the X310's own comb-vs-GPS offset stepped from ~+3730 ns to ~+3679 ns
between reps 7 and 8 and stayed there, inflating that run's scatter from ~2.5 ns to 21.8 ns.
A ~50 ns step in a quantity that is otherwise stable to 2 ns deserves its own look before
the VHF arm is run.

## Status

Two of three arms are solid, the mechanism for simultaneous capture works, and the method
itself is worth 2–4 ns. The third arm needs the absolute epoch identification resolved
before the splitter is moved to the WBX for VHF.

---

## Headline figure, added 2026-09-25 when the distilled memory graduated here

**The comb+PPS chain on an RTL-SDR agrees with a GPS-disciplined X310 to 11 ns** — and the **350 ns**
that preceded that number was the **DDC LO phase**, which is arbitrary on every capture for a tuned
receiver and is removed by the comb's common-mode phase.

Recorded explicitly because the figure was absent from this page while the memory index carried it. It
is a headline result of the project, so it must live where it can be found rather than only in a
one-line index entry that is about to be removed.
