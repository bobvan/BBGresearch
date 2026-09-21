# The injector is not disconnected — it reaches MF and not 10 MHz

**Date:** 2026-09-21 · **Confidence:** measured, toggled, with recovery ·
**Supersedes:** my own claim earlier the same evening that *"the injector's RF output is
not reaching either dongle."* That was wrong about both signals.

## What was claimed, and why it was wrong

After a PSU swap and the removal of two USB hubs, `tools/prerun.py` failed its RF proof:
the comb toggle moved **−2.38 dB** where **+6.00** was required. A sweep of both dongles
at 10 MHz found no comb and no PPS. Since the TICC still saw SDP0 pulsing and both
dongles heard AM carriers at 76 dB, the conclusion drawn was that the PHC and antennas
were fine and **the injector's RF output reached neither dongle**.

**Every measurement in that chain was correct. The conclusion was not**, because every arm
of it was taken at **10 MHz**, and the property being inferred was treated as
frequency-independent.

## What is actually true

| | 925 kHz (MF) | 10 MHz |
|---|---|---|
| **PPS (SDP0)** on BBG0 | **present** | not detectable |
| **comb (SDP1)** on BBG0 | **present** | not detectable |
| either, on BBG1 | untested | not detectable |

**Same dongle, same leg, same cabling — only the tune frequency differs.** That is the
controlled comparison the original sweep lacked.

### The PPS, by parity

SDP0 runs at 50% duty (the i210 returns `EOPNOTSUPP` for `PTP_PEROUT_DUTY_CYCLE`), so its
1 Hz harmonic family is **odd-only**. Envelope spectrum on BBG0, 8 s at 925 kHz:

| | odd harmonics | even harmonics | **split** |
|---|---|---|---|
| SDP0 armed | 18.1 dB | 11.1 dB | **+7.1** |
| SDP0 disarmed | 14.3 | 15.3 | **−1.0** |
| SDP0 re-armed | 17.7 | 10.3 | **+7.4** |

**Score the asymmetry, not the level.** The odd-harmonic mean moved only 3.8 dB — arguable.
The *split* moved 8.1 dB, because it is differential: anything lifting the whole envelope
floor raises odd and even together and cancels. Odd-only harmonics are a property of the
waveform, so their excess over the evens is a signature a floor change cannot fake.
Generalises: **where a waveform implies a parity structure, the asymmetry is the observable.**

A 60/120 Hz family was present in all three arms and unchanged by the toggle — supply
ripple, not ours, and with the opposite parity (evens dominant, the full-wave-rectifier
signature). Two families, opposite parity, one ours and one not, separated by what the
toggle did and did not move.

### The comb, by grid position

Bins appearing >20 dB over **both** OFF arms: 319, collapsing to 71 distinct peaks.
Against the 32 kHz grid **in RF**:

| baseband | RF | RF / 32 kHz | on grid? |
|---|---|---|---|
| 3.00 kHz | 928.00 kHz | **29.0000** | yes |
| 7.46 | 932.46 | 29.1394 | no |
| 35.00 | 960.00 | **30.0000** | yes |
| 62.55 | 987.55 | 30.8609 | no |
| 67.00 | 992.00 | **31.0000** | yes |
| 99.00 | 1024.00 | **32.0000** | yes |

The "no" rows sit at **0.1394 and 0.8609 of a spacing — ±4.46 kHz from each line**, which
is the SYSTIM 8 ns tick-quantization PM sideband at ~4.4 kHz, arriving as an independent
re-confirmation of a known mechanism. Carrier plus both sidebands, three interleaved
families at 32 kHz spacing, which is why a naive median peak spacing read 27.5 kHz.

## Three discriminators, two of which returned confident wrong verdicts

All three failures pointed the same way — toward confirming the belief already held.

1. **Rival-grid comparison on the raw spectrum printed "NO COMB AT MF."** Every grid rose
   26–52 dB when SDP1 was armed, so something large had arrived; but the verdict required
   32 kHz to beat its rivals by 3 dB, and `comb_grid_db` is already known to be
   carrier-contaminated at MF (65 dB with no comb at all). **A statistic that cannot be
   selective still prints a verdict.**
2. **The difference spectrum returned ±300 dB.** Medians of a signed difference go
   negative, hit the `1e-30` floor, and the log explodes — nonsense, confidently formatted.
3. **The peak-spacing test — the one that worked — was first run in BASEBAND**, where it
   found **0 of 71** peaks within 0.02 of a 32 kHz multiple. The comb sits on the **RF**
   grid and `fc mod 32000 = 29000`, so the whole family is offset by 29 kHz in baseband.
   That would have been read as absence.

**The check that disagreed with the standing belief was the one that was right**, and it
was only reached because a colleague's framing made the negative result expensive enough
to test properly.

## ⚠ CORRECTION, same evening: this is a REGRESSION, not a design roll-off

The first version of this section called the frequency dependence a roll-off and named the
7 dB comb pad against the comb's 1/f envelope as the leading cause. **That is wrong, and it
is wrong in the direction that would have made Bob stop looking**, because a roll-off is a
characteristic you live with while a regression is a fault you find. Credit: Caleb, who
produced the history.

**The 10 MHz path was verified working two hours before it vanished**, and both ends are
checkable on disk rather than remembered:

| time | evidence | 10 MHz comb |
|---|---|---|
| 08:50:50 | `wwv-pilot.jsonl` gate record, `32000` scored **23.79 dB**, rivals max 19.14 | working |
| 14:29:46 – **15:00:44** | `splithalf-3s.jsonl`, **40 comb-referenced blocks** returning ppm ~1.08 with diff_ppm ~0.005 | working |
| **15:02:41** | `combcurve.json`: `comb_verified: true` with `SDP1: "2 1"` armed | working |
| **16:55:02** | host boot — the PSU swap and hub removal | — |
| ~17:30 | `prerun.py` RF proof, both dongles | **undetectable** |

So both facts hold at once and they are not in tension: **the effect is frequency-dependent
(MF present, 10 MHz absent, same dongle, same evening) AND the 10 MHz path was good hours
earlier.** Together they describe a fault introduced inside that window whose loss rises
with frequency — a partially seated connector, a disturbed pad, a cracked joint on the comb
leg. Mechanical cause, frequency-dependent signature.

The PSU/hub work sits inside the bracket and is the leading suspect, **not a proven cause** —
the window also contains anything else that happened in those two hours, unobserved.

**A fourth citation was offered and is deliberately absent above.** The same run was reported
as scoring `+24.11 dB, spread 40.0 dB`. That number is **not on disk** — `arm_and_verify`
returns the rival-grid score dict, and the caller did `ok = bool(arm_and_verify(...))`,
keeping the truthiness and discarding the evidence, so the score existed only in a terminal.
It is almost certainly real. **Real and checkable are different properties and only one of
them belongs in a citation**, so the row above quotes the verdict and the pin state, which
are on disk, and not the number, which is not. Fixed at source in `d555353`.

The instructive part is where the rule already lived. `wwvrun.py` states it in its own
comments — *"The verification is a CONDITION OF THE RUN, so it is written into the output
file, not merely printed. A gate whose result lives only in a log cannot be checked against
the data afterwards"* — and `combcurve.py` **imports its verifier from that file**.
Importing a verifier does not import its discipline: the gate was treated as a precondition
to pass rather than as data to keep.

## What this changes

- The injector is **not disconnected**, and it is **not a design limit either**. It is a
  regression with a last-known-good timestamp, which is a much smaller thing to hunt.
- **Comb-referenced work at MF is available now.** An earlier note declaring all
  comb-referenced measurement blocked was wrong; it is blocked at 10 MHz, not at MF.
- BBG1's leg remains untested at MF, and a null at 10 MHz — the frequency where the comb
  is weakest and the pad is in circuit — is close to uninformative about it.

## Method note carried forward

Every arm of the original wrong conclusion was measured at one frequency, and the
conclusion was stated without one. **A property measured at a single point on an axis is
not a property of the system.** The same shape appears in this project's record as
*nothing wrong, only the scope*: each artefact correct, its scope wrong.
