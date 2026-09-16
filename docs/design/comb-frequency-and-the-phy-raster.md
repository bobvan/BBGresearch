# Choosing a comb frequency that cannot collide with the node's own Ethernet PHY

**2026-09-16.** Survey identified a 156,249.2039 Hz comb — **125 MHz / 800**, the clock tree of a
gigabit Ethernet PHY — radiating into the receiver's coax at **37–45 dB over local median**
across the VHF TV band, and localised it by elimination and by an 18.9 dB improvement from
re-routing the cable.

**That makes it a BBG design problem, not a bench artifact.** Every BBG node is an
Ethernet-connected box with an antenna feed, and the digital board carries a NIC by design. Each
node will contain this emitter, inches from its own coax, and **a node cannot switch off its own
PHY** — the link is load-bearing.

## The node case differs from the bench case, and it is worse

On the bench the emitter is an X310 copper SFP with a free-running crystal, measured at −5.095 ppm
against the lab references. Its lines drift relative to ours.

**On a BBG node they will not drift, because they share a crystal.** The i210 derives both its
PHY clocking and SYSTIM from **one 25 MHz crystal** ([[i226-clocking-and-synce]]): 125 MHz is
25 × 5, and the comb is 125 MHz / 800. Our own comb is a PEROUT divided from the same SYSTIM. So
the ratio between the interfering raster and our comb is an **exact rational number, independent
of crystal error, temperature and discipline**.

Every consequence of that is unfavourable except one:

- a collision is **permanent**, not a transient overlap that averages away;
- it cannot be escaped by waiting, re-observing, or steering the PHC;
- **but it is exactly predictable at design time**, which is what the rest of this document uses.

## The parity argument

A 50% square emits **odd** harmonics only, so our comb's lines sit at `odd × f_c`.

The PHY raster sits at `m × 156250`, and

```
156250 = 2 × 5⁷        — an EVEN number of hertz
```

so **every raster line is an even integer number of hertz**, for every `m`.

> **If `f_c` is an ODD number of hertz, then `odd × f_c` is odd, and an odd integer can never
> equal an even one. The two combs cannot share a line. Ever.**

No margin, no probability, no dependence on how well anything is disciplined — it is parity.

### Which frequencies are available

`f_c` must have an integer-nanosecond period dividing one second ([[comb-period-must-divide-one-second]]),
so `f_c` divides `10⁹ = 2⁹ × 5⁹`. The **odd** divisors are exactly the powers of five.

| f_c (Hz) | per_ns | SYSTIM ticks | reach vs 32 kHz | ambiguity | pulse window | collisions |
|---|---|---|---|---|---|---|
| 15 625 | 64 000 | 8000 | −6.2 dB | 32 µs | ±16 µs | **none** |
| 32 000 *(current)* | 31 250 | 3906.25 | — | 15.6 µs | ±7.8 µs | every 40 MHz |
| 64 000 | 15 625 | 1953.12 | +6.0 dB | 7.8 µs | ±3.9 µs | every 80 MHz |
| **78 125** | **12 800** | **1600** | **+7.8 dB** | **6.4 µs** | **±3.2 µs** | **none** |
| 200 000 | 5 000 | 625 | +15.9 dB | 2.5 µs | ±1.25 µs | every 10 MHz |
| **390 625** | **2 560** | **320** | **+21.7 dB** | **1.28 µs** | **±640 ns** | **none** |
| 500 000 | 2 000 | 250 | +23.9 dB | 1.0 µs | ±500 ns | every 5 MHz |

**Both odd candidates beat their nearest even neighbour on every axis at once:**

- **78 125 Hz vs 64 kHz** — more reach (+7.8 vs +6.0 dB) *and* no collisions instead of one per 80 MHz.
- **390 625 Hz vs 500 kHz** — 2.2 dB less reach, but no collisions instead of one every 5 MHz
  (i.e. one inside nearly every 6 MHz television channel), *and* a 28% wider pulse window.

**And both land on exact SYSTIM tick boundaries**, which the current 32 kHz does not: `per_ns/8`
is 1600 and 320 against 3906.25. Not a requirement — the i210 carries a fractional residue
register — but it removes a deterministic edge-placement jitter term for free.

## Recommendation, and what it is gated on

**78 125 Hz is a strictly-better drop-in for 32 kHz**: +7.8 dB of reach, no raster collisions, an
exact tick boundary, and a ±3.2 µs pulse window that is still **13× the worst quoted pulse-edge
noise** (~±250 ns, [[atomichron-reference-swap]]).

**390 625 Hz is the UHF-reach option**, and it is the one to compare against 500 kHz rather than
500 kHz against 200 kHz. Its ±640 ns window is only ~2.6× the worst pulse noise, so it inherits
the caveat from [[comb-frequency-vs-reach]]: the **pulse** is the binding constraint, not the comb,
and slips run 20.6% in the lowest pulse-σ decile.

**Neither should be adopted on reach grounds yet.** The reach measurement motivating a change is
still confounded — see the gain caveat in
[the end-to-end run](../measurements/2026-09-14-i210-injector-end-to-end.md) — and the terminated-
antenna-port test settles that for the price of one 50 Ω terminator. **The collision argument,
however, is not confounded by anything**, because it is arithmetic. It stands on its own and is a
reason to prefer an odd frequency whatever the reach turns out to be.

## What this does not cover

Only the **156.25 kHz raster**. A PHY radiates other spurs — 25 MHz and 125 MHz themselves, and
whatever the switching supply contributes — and parity says nothing about those. It also assumes
the node's PHY is a gigabit part clocked at 125 MHz; a different link rate moves the raster and
the argument must be redone, though the *method* transfers unchanged.

Nor does it remove the need for layout work. The 18.9 dB Survey recovered by re-routing one cable
says the coupling is a layout problem with a layout fix, and that belongs in the board and
enclosure notes alongside the per-frequency isolation treatment in [[injector-shielding-rule]].
**Avoiding the collision and reducing the coupling are complementary, not alternatives** — parity
protects our comb's lines, not the 38 raster lines per television channel that land on everything
else.
