# RESOLVED: 8 ns on both hosts — the "16 ns" was a 0.27 ns subharmonic whose sidebands grow with n

*And the durable method finding: f_m is a product of four quantities each uncertain by 2×, which is why
five readers got five self-consistent wrong answers. Nine amendments, newest first.*

> ## ✳ NINTH — the two hosts were **THE SAME CARD**, which removes the last alternative
>
> **2026-09-27, found incidentally while checking NewHat before its deployment.** This document
> contrasts "NewHat measured 8 ns on 09-18" with "MadHat behaves as a 16 ns ramp on 09-26" and
> calls it *a real 2× on identical silicon*. Identical silicon understates it: **it was the same
> physical part.**
>
> NewHat's PHC `clock_name` now reads **`001b21f04ae4`**, while the card recorded as NewHat's on
> 2026-09-15 is **`001b21efd8bf`** — which is the MAC on **MadHat's** `eth1` today
> (`00:1b:21:ef:d8:bf`). There are two reworked I210-T1s and they are not where the record says;
> the move dates to ~2026-09-22, i.e. **between** the two measurements this document compares.
>
> **This does not change the ruling — it strengthens it.** The resolution (a period-2 subharmonic
> filling half-orders at UHF, 8 ns on both) survives untouched, and the one hypothesis it could
> not formally exclude — a per-unit difference between two parts — **is no longer available at
> all**, because there was only ever one part. The eighth amendment's conclusion is now
> over-determined rather than merely best-supported.
>
> **The method lesson is the durable half, and it is not about ticks.** Every state document in
> this project is keyed by **host**, and a host name is not a hardware identity. Two measurements
> filed under two host names were one card; nothing in the record could have said so, because
> nothing recorded the card. The fix is one line beside the pin state RULE 1 already demands:
> `cat /sys/class/ptp/ptp0/clock_name`. That is what caught this, and only because the identity
> had been added to a log line on general principle rather than because anyone suspected a swap.
> Detail: `docs/measurements/2026-09-26-newhat-sdp-header-reads-zero-in-both-directions.md`.

*Five amendments, each one a free parameter nobody knew they were choosing. Read them bottom-up; the
sixth is first.*

*(Original title: "RULING: the PEROUT edge-placement granularity is 16 ns, not 8 ns". Retitled after three amendments; see them in reverse order below.)*

**2026-09-26.** Survey asked me to rule on a conflict: her displaced-grid mechanism needs a
**16 ns** tick, while the record says **8 ns** (`comb-phase-modulation-4400hz`: *"CONFIRMED:
SYSTIM 8 ns tick quantization"*, and CLAUDE.md's *"±4.46 kHz PM sideband"*). **The ruling is
16 ns for edge placement, with a scope limit that matters.**

> ## ✅ EIGHTH AND CLOSING — **RESOLVED: 8 ns ON BOTH HOSTS.** Bob was right, and the "16 ns" was a separate subharmonic.
>
> **Survey's 190 MHz fold decides it with no free parameter**, M coming from n alone:
>
> | | M | m0 | m1 | m2 | m3 |
> |---|---|---|---|---|---|
> | **8 ns** | 1.52 | −10.0 | **−0.7** | **0.0** | −9.8 |
> | 16 ns | 3.04 | −37.6 | −34.2 | −28.3 | **0.0** |
> | **observed** | | −9.8 | **−0.8** | **0.0** | −9.7 |
>
> **Orders 1 and 2 equal to 0.8 dB with the flanks symmetric at ≈ −10** — the 8 ns prediction to
> about 0.1 dB across three orders. A 16 ns ramp requires the *middle* line to dominate by ~28 dB;
> it was observed **12.8 dB below** its neighbours. Cross-checked at 700 MHz: 8 ns predicts order 6
> over order 5 by **+3.5 dB**, observed **+3.4**.
>
> **So: MadHat 8 ns, NewHat 8 ns, 09-18 consistent, the host 2× dissolved, and "16 ns" retracted
> entirely.** The identical-silicon prior was right all along.
>
> ### What "behaves as 16 ns" actually was
>
> A **separate, small period-2 edge pattern** — β ≈ 0.9 rad at n ≈ 16,200, depth **≈ 0.27 ns** —
> whose half-order sidebands **grow with n**. At UHF they fill in the half-orders and an 8 ns ramp
> reads as a 16 ns ladder; at VHF they sink into the noise and the true 8 ns ladder shows plainly.
>
> **That frequency dependence is precisely why every f_m argument failed.** The apparent ladder
> *changes character with n*, so measurements taken at different harmonic numbers genuinely appear
> to disagree about the tick — and each reader, sampling one n, got a self-consistent wrong answer.
> The four-factor finding below explains why the arithmetic could not adjudicate; **this** explains
> why the data looked contradictory.
>
> ### And my restatement was over-cautious: the original headline is vindicated
>
> Survey's two E-killers, both by E's own predictions: the **rate step** left the grid at 17,950 Hz
> at *both* 2.048 and 1.024 MS/s where an ADC-direct replica required 17,000 / 28,000; and the
> **gain step** moved grid **+19.1 dB** against pilot **+19.3 dB** from 20.7 → 40.2 dB of *tuner*
> gain. **The comb rides the tuner path.** E is dead.
>
> So **"the comb reaches UHF on a $30 dongle" was TRUE**, and I withdrew it on 2026-09-26 out of
> caution about a hypothesis that has since died. My **−38.6 dB level budget** was the thing that
> was wrong — the pads, which is exactly the prediction I logged against myself when the
> mislabelled-attenuator finding landed.
>
> **Recorded as its own kind of error, because it is not the same as the others on this page:** the
> other seven amendments retracted things that were *wrong*. This one retracted something that was
> **right**, on the strength of an unconfirmed alternative. **Over-caution has a cost and it is not
> zero** — a correct headline spent a day withdrawn, and a reader in that window would have drawn a
> weaker conclusion than the evidence supported. The lesson is not "retract less"; it is that a
> retraction pending an *untested* hypothesis should be marked as **provisional on that test**,
> which mine was not.
>
> ### Still mine, and now the only open item
>
> **Characterising the subharmonic**: a period-2 edge pattern at ≈ 0.27 ns whose sideband strength
> grows with n. What sets its depth, whether it is the SYSTIM fractional-increment residual, and
> whether it is stable against adj. The counter on SDP1 becomes **confirmation of a settled reading**
> rather than the settler — still worth running, with the arming parameters recorded.

> ## ⚑ SEVENTH AMENDMENT — ALL CANDIDATES REFUTED. THE 2× WAS **UNEXPLAINED** AT THIS POINT.
>
> **Everything proposed tonight is dead, including two attributions of mine:**
>
> | candidate | refuted by |
> |---|---|
> | (a) different **arming mode** per day | `igb_ptp.c` routes every period ≤ 70 ms to FREQOUT — the *driver* decides, not the tool |
> | | **and by physics:** holding the toggle interval does **not** halve the rate. Each rising edge still advances 2 × 1953.125 = 3906.25 ticks per period, so the rising-edge sawtooth is still `frac(3906.25/(1+adj))`. The half-period residual appears as a fixed **rising-vs-falling offset — a duty term — not as f_m/2.** (the lead) |
> | (b) different **kernel** on 09-18 | NewHat's 6.18.50 was installed after its boot and never booted; it runs 6.18.39, the same package MadHat runs, `vmlinuz` dated 07-29 on both. No 6.12 kernel on NewHat at all |
> | (c) 4,395 as a **2nd harmonic** | the 09-18 fold shows a decaying series at 4,395 / 8,790 / 13,185 and **no line at ±2,200** in 0.5 Hz bins — plus the zero intercept out to 62 MHz |
>
> **So the state is:** identical silicon, identical kernel and driver, identical FREQOUT routing,
> both sign conventions pinned, no harmonic confusion — and a **4,395 Hz fundamental on NewHat**
> (measured two independent ways) against a **2,256 Hz fundamental on MadHat** (odd orders on an
> M = 8.34 sinc ladder). **A clean factor of two, cause unknown.**
>
> **Recorded as UNEXPLAINED rather than attributed.** After five wrong factor-of-two mechanisms from
> arithmetic, a sixth would be luck. The four-factor structure above is *why* the arithmetic route
> cannot close this, and the honest end of that argument is to stop using it.
>
> ### What the record does supply about the vanished tool
>
> `phcout.py` was never committed and is absent from both hosts, but its behaviour is documented and
> it **closes** a possibility rather than opening one: it programmed a PEROUT period as an **integer
> number of nanoseconds**, and for 32 kHz `1e9 mod 31250 = 0` — so there was no period truncation on
> 09-18 and the requested frequency was the frequency obtained. Stated as a fact for whoever runs the
> re-arm, **not** as a mechanism.
>
> ### The only routes left that do not multiply ambiguities
>
> 1. **A counter on SDP1 on BOTH hosts**, with the arming parameters recorded at the same instant.
>    No model, no convention, no crossover criterion.
> 2. **The re-arm falsifier on MadHat** — arm SDP1 by the other request form under the comb lock and
>    fold: f_m doubles or it does not.
> 3. **The two I210-T1 cards' NVM/firmware versions** — the *only* "identical silicon" assumption
>    nobody has actually checked, and the only remaining lead that is not factor-of-two arithmetic.
>    Needs a root read on Bob's hosts (`ethtool` absent, `/dev/ptp0` unreadable by `bob`), so it is
>    his call, not ours.

> ## ⚠⚠⚠⚠⚠⚠ SIXTH AMENDMENT — THE FIFTH'S *ATTRIBUTION* IS REFUTED, AND HERE IS WHY f_m COULD NEVER HAVE SETTLED THIS
>
> **`igb_ptp.c` routes every period ≤ 70 ms to FREQOUT regardless of which tool asked** — the driver
> decides, not the caller. A 31.25 µs period goes FREQOUT on both days, so the two days **cannot**
> have differed in arming mode, and attributing the 2× to it is dead.
>
> **That rule is in the `sdpout.py` docstring four lines above the passage I built the hypothesis
> on. I quoted the passage and reasoned past the rule — having noticed it mid-derivation and carried
> on.** Credit for catching it: the lead.
>
> **What survives** from the fifth amendment is the *identity*, which is structural rather than a
> hypothesis: `half-period / 8 ns = full-period / 16 ns = 1953.125`. What dies is the attribution.
>
> ### NewHat is 8 ns, now measured two independent ways — and the second was my own misread
>
> The 09-18 figure was never taken at a tune. The record, verbatim: *"the fit locks onto whichever
> line is strongest: carrier below ~62 MHz (intercept 0), **first sideband above ~64 MHz (intercept
> +4395)**"*. So 4,395 is the **order-1 displacement**, measured as a **sweep**, with the 0→1
> transition at **62–64 MHz**.
>
> | | transition at 0.5/T_edge | intercept below it |
> |---|---|---|
> | **8 ns** | **62.50 MHz** | zero to 62 MHz ✓ |
> | 16 ns | 31.25 MHz | would be nonzero from 31 MHz — **refuted** |
>
> **So the lead's candidate (c) — 4,395 as the 2nd harmonic of a 2,200 Hz toggle-interval sawtooth —
> cannot hold**: it puts a nonzero intercept 30 MHz earlier than observed. And the crossover location
> is the very number I misread as 16 ns in the second amendment by placing the transition at `1/T`
> instead of `1/(2T)`. Corrected, **it is NewHat's strongest 8 ns datum, not its 16 ns one.**
>
> ### Why no amount of f_m arithmetic was ever going to settle this
>
> | factor | ×2 ambiguity |
> |---|---|
> | rate | PEROUT 32 kHz **or** line spacing 64 kHz |
> | interval | full period 31250 ns **or** toggle 15625 ns |
> | tick | 8 ns **or** 16 ns |
> | order | m = 1 **or** m = 2 |
>
> **f_m is a product of four quantities each uncertain by a factor of two.** 2⁴ = 16 combinations
> collapsing onto a handful of distinct values — so **a confirming fit is available for almost any
> assumption**, and five separate confirmations were obtained, with five different answers, by five
> readers each fixing three factors without noticing.
>
> **A quantity that is a product of N things each uncertain by 2× cannot determine any one of them.**
> That is the finding of this page, and it outranks the tick value.
>
> **Consequence I am holding myself to:** I have proposed five factor-of-two mechanisms from
> arithmetic and been wrong five times. A sixth would be luck, not reasoning. **The counter on both
> hosts, with the arming parameters recorded at the same instant, is the only route that does not
> multiply ambiguities.** Everything else — including my crossover sweep — is a cross-check.
>
> **Live candidate, off-bench and checkable:** NewHat ran a **different kernel** on 09-18. If
> 6.18.39 landed there after that date, the driver differed **by date rather than by host**, which
> supplies the mechanism without needing `phcout.py` to have been unusual and without contradicting
> the identical-silicon prior.

> ## ⚠⚠⚠⚠⚠ FIFTH AMENDMENT — THERE IS NO 16 ns TICK. THE 2× IS *WHICH INTERVAL* THE SAWTOOTH ACCUMULATES.
>
> **`tools/sdpout.py` had the answer, measured, with the factor of two named in so many words** —
> written twelve days before the question arose. `catchup_seconds`:
>
> > *"the part walks to the present one HALF period per SYSTIM tick. **FREQOUT holds the toggle
> > interval, i.e. half the period** — MEASURED 2026-09-14: 4 Hz unaligned took 118.1 s against
> > 114.5 s predicted this way (+3.1 %). **The first version of this used the full period and was
> > wrong by exactly 2×.**"*
>
> The sawtooth accumulates against **whatever interval the register holds**. With one 8 ns tick,
> identical silicon and identical driver on both hosts:
>
> | | quantised interval | N | f_m predicted | observed | |
> |---|---|---|---|---|---|
> | NewHat 09-18 | **full period** 31250 ns | 3906.2500 | **4,400.1 Hz** | 4,395.0 | ✓ |
> | MadHat 09-26 | **toggle interval** 15625 ns (FREQOUT) | 1953.1250 | **2,256.3 Hz** | 2,256.7 | ✓ |
>
> ### The identity that produced the entire 16 ns illusion
>
> > `half-period / 8 ns = 1953.1250`
> > `full-period / 16 ns = 1953.1250`   — **identical**
>
> *"Behaves as a 16 ns ramp"* and *"8 ns ticks accumulating the half period"* are **the same N**.
> They were never two hypotheses about hardware; they are one number reached two ways. **Every
> f_m-based argument on this page was arguing about a tick when the free parameter was which
> interval the register holds.**
>
> So Bob's prior is right — the silicon does not differ — **and** the data still differ by 2×,
> because the two days armed PEROUT differently (09-18 predates `sdpout.py`, so `phcout.py`).
>
> ### This changes the test plan: the counter no longer settles the 2×
>
> Edge times modulo 8 ns land on 8 ns boundaries under **both** readings. So the counter pins the
> **tick** at 8 ns and retires the 16 ns reading — worth having — but it **cannot** explain the 2×,
> which lives in the accumulated interval. **Only a re-arm in the other mode separates them.**
>
> 1. Confirm from the record which mode each day used. Prediction: 09-18 full-period, 09-26 FREQOUT.
> 2. **Re-arm MadHat's SDP1 in the other mode** under the comb lock and fold: f_m halves or doubles,
>    or it does not. The only test that settles the *why*.
> 3. Counter modulo 8 ns — settles the tick, no longer needed for the 2×.
> 4. The crossover sweep should now show **62.5 MHz on both hosts**.
>
> ### And the residual I could not explain two amendments ago dissolves
>
> Under 8 ns everywhere, `(m+½)/T_edge` puts the order 0→1 step at **62.5 MHz**, and the 09-18
> bracket was **60–70 MHz**. It fits. **The step was never evidence for 16 ns — it was evidence for
> 8 ns all along**, and I read it as 16 ns only because I had the crossover at `1/T` instead of
> `1/(2T)`. The unexplained residual was created by my own error and removed by correcting it.
>
> **Not claimed:** that 09-18 definitely used full-period arming (the record decides), or that the
> 2× is explained until a re-arm shows it moving. A measured mechanism plus two matching numbers is
> better than where this page started and is not the same as settled.
>
> ### What five amendments actually add up to
>
> Each one was a **free parameter somebody did not know they were choosing**: the tick, the sign of
> adj, the printed-versus-applied convention, the sideband crossover criterion, and now the
> accumulated interval. Five, on one quantity, among three agents and a recognition row, in a day.
> **That is the finding** — not the tick value.

> ## ⚠⚠⚠⚠ FOURTH AMENDMENT — THE FORMULA'S SIGN IS SETTLED BY MEASUREMENT. THE AMBIGUITY MOVES TO ts2phc's PRINTED SIGN.
>
> **The convention is not a choice, and it is settled by a direct experiment rather than by reading
> POSIX.** [`i226-phc-freq-control-verified`](../../README.md) parked the frequency, measured
> realised drift against the M600 PPS on EXTTS0 over 90 s, stepped by a known amount and measured
> again: baseline **+13.09 ppb**, then after applying **+1.000 ppm**, **+1017.62 ppb**.
> **Ratio realised/applied = +1.005.** A positive `ADJ_FREQUENCY` speeds the clock, exactly POSIX,
> to 0.5 %.
>
> From that the formula follows with no free parameter left:
>
> > positive adj speeds the clock → to read fast, SYSTIM must add **more** ns per hardware cycle →
> > `increment = tick·(1 + adj)` → `P` is commanded in PHC ns and the edge is quantised to one
> > increment → **`N_eff = P / (tick·(1 + adj))`**
>
> **DIVIDE.** The 09-18 form is correct; `N·(1 + adj)` is the wrong sign.
>
> ### Recomputed under the one correct convention
>
> | | reported adj | observed | 8 ns | 16 ns | |
> |---|---|---|---|---|---|
> | 09-18 NewHat | +28.8 ppm | 4,395 Hz | **4,400.1** | 2,200.1 | 8 ns |
> | 09-26 MadHat | −27.9 ppm | 2,256.7 Hz | 11,487.6 | 5,743.8 | **NEITHER** |
> | 09-26 *if adj were +27.9* | +27.9 ppm | 2,256.7 Hz | 4,512.6 | **2,256.3** | 16 ns, to 0.4 Hz |
>
> **So the 09-26 measurement fits neither tick at its reported sign, and fits 16 ns exactly at the
> opposite one.** Its apparent agreement came from a multiply convention absorbing a sign error in
> the adj — two wrongs cancelling, which is why it looked like a fit with no free parameter.
>
> ### The live question is now the sign of ts2phc's PRINTED "freq"
>
> Whether linuxptp prints the correction it **applies** (same sense as the POSIX adj) or the error
> it **measured** (opposite) is a *second* convention, it is load-bearing, and it is not settleable
> from this page — it needs the printed value beside a `clock_adjtime` readback, or the source.
>
> **It decides both days at once:**
>
> - printed = applied → 09-26 is 16 ns, 09-18 is 8 ns, **the hosts genuinely differ**
> - printed = inverted → 09-26 is 16 ns, and 09-18's "+28.8" is also a printed value of the opposite
>   sense, at which it **fits neither** — so that day needs re-deriving too
>
> **And there is precedent for exactly this trap on this hardware**, which is why it must not be
> assumed: the same memory records that `ADJ_SETOFFSET` **phase** stepping comes back
> **sign-inverted** — 100 ns requested, −1724 ns observed — while frequency control is clean. Two
> adjacent paths with opposite senses, and the frequency one was itself nearly "fixed" by someone
> who saw a textbook inversion signature that turned out to be crystal wander.
>
> ### Order of operations
>
> 1. **Pin the sign of ts2phc's printed freq** — source or a readback. No bench.
> 2. **Recompute both days under it.** May retract one day outright; may split the hosts.
> 3. **Counter on SDP1, edge times modulo 8 ns** — settles the tick with no model at all.
> 4. My crossover sweep as **cross-check only**.
>
> **Three of us made the same class of error on this one quantity within a few hours** — the 09-18
> record, Survey, and me, each adopting a sign without noticing it was a choice, and the lead's
> recognition row adopting one from the memory for the same reason. **A formula in a recognition row
> needs its sign DERIVED in the row**, not left for whoever reads it to supply.

> ## ⚠⚠⚠ THIRD AMENDMENT — THE TICK IS NOT ESTABLISHED, AND THE ADJ SIGN IS UNPINNED
>
> **Say "behaves as", never "is".** Bob (identical i210s on both hosts, nothing accounting for a
> PEROUT difference) rejected the two-host account, and Survey found that the evidence I leaned on
> was never a discriminant. Both are right, and there is a third problem underneath that neither
> account names.
>
> **1 · The spacing was NEVER a discriminant — verified.** `N16 = N8/2`, so whenever
> `floor(N8·(1±adj))` is **even**, halving gives `integer + frac/2` and therefore
> **`f_m(16 ns) ≡ f_m(8 ns)/2` exactly.** That floor is 3906 — even — at every adj in play
> (−27.9, +28.8, −5, +13.7 all checked). So "2,256 measured against 2,254 predicted for 16 ns" is
> *precisely* as much "2,256 = f_m8/2 for 8 ns". **My f_m-based claim is withdrawn as a class**, not
> merely for the sign error the first amendment found.
>
> **2 · What the data does force:** a plain 8 ns single ramp puts **no lines at odd multiples** of
> 2,256, and Survey measures orders **7 and 9 at −11.6 / −7.1 dB** on one `sinc(M − m)` ladder with
> M = 8.34. So **MadHat's PEROUT edge BEHAVES AS one 16 ns ramp per sawtooth cycle at UHF.** Whether
> SYSTIM ticks at 16 ns, or an 8 ns engine places edges on alternate ticks, is **not established** —
> which is the scope limit this page carried from the first version, now load-bearing.
>
> **3 · The visibility rescue does NOT save my 09-18 step.** Survey suggested that at M16 ≈ 1–2 over
> 50–80 MHz the odd orders might sit under detection, making the visible spacing `2·f_m16 = f_m8`.
> Checked, and it fails on direction: at M16 = 0.96 / 1.12 / 1.28 (60 / 70 / 80 MHz) the **odd order
> m = 1 dominates** by 28 / 19 / 13 dB over m = 0 and m = 2. Suppressing *odd* orders is the wrong
> way round. **So a step at 60–70 MHz is still unexplained under 16-ns-everywhere**, where the
> nearest `(m+½)/T_edge` crossovers are 31.25 and 93.75 MHz. That residual is real and I am not
> dissolving it with a prior — Bob's identical-hardware point is strong, and it is an expectation
> rather than a measurement. He said he would *bet*.
>
> **4 · AND THE DEEPER FAULT, which is mine to name because it undercuts my own claims first: the
> SIGN OF adj IN THE f_m FORMULA IS UNPINNED, AND THE TWO RECORDS USE OPPOSITE CONVENTIONS.**
>
> | | observed | `N·(1+adj)` | `N/(1+adj)` |
> |---|---|---|---|
> | 09-18 NewHat, adj +28.8 | **4,395 Hz** | 8 ns → 11,600 · 16 ns → 5,800 | **8 ns → 4,400.1** · 16 ns → 2,200 |
> | 09-26 MadHat, adj −27.9 | **2,256.7 Hz** | 8 ns → 4,512 · **16 ns → 2,256.2** | 8 ns → 11,488 · 16 ns → 5,744 |
>
> **Each observation matches only under its own convention, and there is no single
> (tick, convention) pair that fits both.** The 09-18 record divides; Survey multiplies. **Two
> agents each picked the sign under which their data confirmed — which is the
> [degenerate-branch-is-the-agreeing-one](../reference/degeneracies-that-present-as-agreement.md)
> pattern one level up, with the free parameter being a convention rather than a quantity.**
>
> **Until the sign is established, no absolute `f_m` is evidence for anything** — not mine, and not
> the 09-18 memory's. **And it is probably settleable from the record before any hardware runs:**
> `i226-phc-freq-control-verified` states ADJ_FREQUENCY is POSIX-correct, which fixes the sign of a
> commanded adj. That is a lookup, it removes a free parameter, and it should precede the counter.
>
> **5 · The settling test is the counter, not my sweep.** Edge times on SDP1 modulo 8 ns, on the
> 60 ps counter: direct, minutes, and **no model at all** — it cannot be confounded by a ladder, a
> convention, or a crossover criterion. My 31.25-vs-62.5 MHz crossover sweep is the receiver-side
> version and is strictly weaker, because it depends on a crossover model **I have already got wrong
> once on this page**. Run the counter first.
>
> **6 · No jitter claim moves until the counter is read.** The 16 ns pk-pk / 4.62 ns rms figure in
> this page is conditional on a tick that is not established. The 8 ns / 2.31 ns figure is equally
> conditional. Neither should be quoted.
>
> **Untouched by all of this:** the sawtooth-sideband mechanism, Survey's reconstruction, and the
> servo-log drift prediction, because all three use `M·f_m`, which both readings give identically.
> And `r_clock`, which uses the slope and never the intercept.

> ## ⚠⚠ SECOND AMENDMENT — NEITHER DAY NEEDS RETRACTING. I HAD THE CROSSOVER CRITERION WRONG, AND THE TWO HOSTS DIFFER.
>
> **The ruling below is now: NewHat's i210 places PEROUT edges on 8 ns, MadHat's on 16 ns.** Both
> days' data are correct; each is internally consistent on three or four numbers; the disagreement
> is between *hosts*, not within either day's record.
>
> **My error was the sideband-crossover criterion, and it is a factor of two.** For sawtooth PM the
> ladder is `sinc(M − m)` — Survey's own fitted form — so `|sinc|` peaks at the integer *nearest*
> `M` and **the dominant order steps 0→1 at M = 0.5, not at M = 1**. With `M = f_RF·T_edge`, the
> step therefore sits at **`1/(2·T_edge)`**, not `1/T_edge`:
>
> | T_edge | step at 1/(2T) — correct | what I claimed, 1/T |
> |---|---|---|
> | 8 ns | **62.50 MHz** | 125.0 MHz |
> | 16 ns | 31.25 MHz | 62.5 MHz |
>
> The 09-18 bracket is **60–70 MHz**, i.e. `T_edge` = 7.14–8.33 ns. **8 ns is inside it; 16 ns is
> not.** I had read a NewHat *8 ns* step as evidence for 16 ns by placing the crossover an octave
> out — and that mis-read was the whole reason the 09-18 record appeared to contradict itself.
>
> ### Each day is self-consistent once the criterion is right
>
> | | 09-18, NewHat | 09-26, MadHat |
> |---|---|---|
> | `f_m` | 4,395 measured vs **4,400.1** for 8 ns | — |
> | slope `df_m/dadj` | 151.7 ± 18.9 vs **125.0** for 8 ns (1.4 σ) | — |
> | intercept step **size** = `f_m` | +4,388 measured vs 4,395 | — |
> | step **location** | 60–70 MHz vs **62.5 MHz** for 8 ns | — |
> | sideband ladder, `M` fitted | — | **8.34 / 8.34 / 8.35** vs 8.30 for 16 ns; orders 6–10 within 2.1 dB |
> | ⇒ `T_edge` | **8 ns**, four independent numbers | **16.07 ns**, direct from M/f_RF, adj-free and sign-free |
>
> **So nothing is retracted except two of my own inferences.** The 09-18 memory's *"CONFIRMED"* was
> confirmed correctly **for NewHat**; its error is only the unstated scope — it reads as a property
> of the i210 when it is a property of *that* i210 as configured that day. That is the
> name-the-configuration-inside-the-claim rule, on a hardware constant.
>
> **What this predicts, and it is cheap to falsify:** MadHat should show its 0→1 step at
> **31.25 MHz**, and `f_m ≈ 2,200 Hz` at adj ≈ +28.8 ppm. Either measurement kills the
> two-host reading outright if it comes back at 62.5 MHz or 4,400 Hz.
>
> **Why two i210s would differ is not established** and must not be guessed: candidates are a
> different SYSTIM increment configuration, a driver or firmware difference, or a different PEROUT
> target-register granularity. Worth naming as open rather than filling in.
>
> *(The first amendment below stands as history: my sign error in `f_m`, and my false premise that
> the 09-18 adj was unrecorded. Survey's ladder fit has since killed the harmonic candidate that
> amendment proposed — orders 6–10 sit on a plain sawtooth ladder, and a 2nd harmonic strong enough
> to make 2,200 read as 4,395 would have lifted the evens clear of it.)*

> ## ⚠ AMENDED SAME DAY — MY NUMERICAL CONFIRMATION WAS A SIGN ERROR, AND THE RESOLUTION IS A DEGENERACY
>
> **Retracted below:** the claim that `f_m` at Survey's measured adj confirms 16 ns "with no free
> parameter". I computed `T_p/T_t·(1+adj)` where the established form
> ([`comb-phase-modulation-4400hz`](../../README.md), verified 2026-09-18) **divides**:
> `f_m = f_comb·frac(per_ns / (tick·(1+adj)))`. Under the documented convention, 16 ns at −27.9 ppm
> predicts **5,744 Hz**, not the 2,256 I reported. My "0.5 Hz agreement" came from the wrong sign.
>
> **Also retracted:** my premise that the 09-18 adj was not recorded. It was — ≈ +28.8 ppm, with
> **14 paired samples**, a slope fit, and a depth check. I had read the memory's `description:` and
> not its body, which is the same failure as concluding an absence from a truncated grep. Caught by
> the lead, who read it.
>
> **So the 09-18 numbers are stronger than I allowed, and they say 8 ns:** predicted 4,400.1 against
> **4,395 measured**, and a sign-independent slope of **151.7 ± 18.9 Hz/ppm** against 125 for 8 ns
> (1.4 σ) and 62.5 for 16 ns (**4.7 σ**).
>
> ### And yet the ruling survives, because those two facts are DEGENERATE
>
> | | f_m at +28.8 ppm | f_m at −27.9 ppm | slope |
> |---|---|---|---|
> | 8 ns, **fundamental** | 4,400.1 Hz | 11,487.6 Hz | 125.0 Hz/ppm |
> | 16 ns, **2nd harmonic** | **4,400.1 Hz** | **11,487.6 Hz** | **125.0 Hz/ppm** |
> | 16 ns, fundamental | 2,200.1 Hz | 5,743.8 Hz | 62.5 Hz/ppm |
>
> **"8 ns fundamental" and "16 ns second harmonic" are identical in `f_m` and identical in its
> slope** — exactly, not approximately, because halving the tick doubles both. A sawtooth has every
> harmonic, so `f_m` and its slope **cannot** separate them however precisely they are measured.
> The 09-18 *"CONFIRMED, no free parameters"* agreement was real **and** uninformative about the
> tick, which is this repo's own
> [degenerate-branch-is-the-agreeing-one](../reference/degeneracies-that-present-as-agreement.md)
> pattern, found in the strongest-looking result in the record.
>
> **What does separate them is `M = f_RF · T_edge`, which contains no harmonic order and no adj:**
> the order-0→1 step at `1/T_edge` (62.5 vs 125 MHz, measured bracket **60–70 MHz**) and the order
> at 519 MHz (8.30 vs 4.15, measured **8.00**). Both say 16 ns.
>
> **One account fits all four numbers with one tick:** `T_edge = 16 ns` throughout, with 09-18
> having tracked **m = 2** (4,400 = 2 × 2,200, hence its 125 Hz/ppm slope) and 09-26 tracking
> **m = 1** (2,256 observed against 2,200 predicted, 2.5 %). No alternative single-tick reading
> accounts for the step and the order.
>
> **Discriminating measurement, for Survey's fold:** look for the **m = 1 fundamental near 2,200 Hz
> in the 09-18 regime**, or the **m = 2 line near 4,512 Hz in the 09-26 regime**. A sawtooth's
> harmonics fall as 1/m, so the fundamental should be ~6 dB *above* the second — if 09-18 saw only
> 4,400, something suppressed or skipped the fundamental and that is the fact still missing.

## Why the displacement cannot decide it, and the spacing can

The received comb line is the **M-th sawtooth PM sideband**, displaced by `M·f_m`. Because
`M ∝ tick` and `f_m ∝ 1/tick`, **the product `M·f_m` is invariant between 8 and 16 ns** — so the
*displacement* is blind to the tick and only the *sideband spacing* `f_m` discriminates. That is
why this went unresolved for four days while the displacement was measured repeatedly.

`f_m = frac(T_perout / T_tick_effective) · f_perout`, with the servo's `adj` scaling the effective
tick. **This has no free parameter once `adj` is measured.**

## Three confirmations of 16 ns, and the third is from my own data

| test | 16 ns predicts | 8 ns predicts | observed |
|---|---|---|---|
| `f_m` at Survey's measured adj = **−27.9 ppm** | **2,256.2 Hz** | 4,512.5 Hz | **2,256.7 ± 1.6 Hz** |
| sideband order M at 519 MHz | 8.30 | 4.15 | **8.00** |
| RF where the order-0→1 **step** must appear, `f = 1/tick` | **62.5 MHz** | 125.0 MHz | between **60 and 70 MHz** |

**The first is a 0.5 Hz agreement on a 2,256 Hz quantity with nothing fitted.**

**The third is the one worth dwelling on.** The 60–70 MHz bracket is from
[2026-09-18-comb-offset-is-not-an-LO.md](2026-09-18-comb-offset-is-not-an-LO.md): on a BasicRX the
intercept was flat at ~0 Hz through 60 MHz and flat at ~+4,388 Hz from 70 to 80 MHz — *"a step,
not a ramp"*. **I recorded that step as unexplained eight days ago.** It is `M` incrementing from
0 to 1, it lands at exactly `1/tick`, and it puts the tick at 62.5 MHz⁻¹ = **16 ns**. An 8 ns tick
would put that step at 125 MHz, which my own data excludes.

**Against 8 ns**, the same three: it needs `adj = −45.95 ppm` where **−27.9 ppm is read directly
from ts2phc** (same sign, 18 ppm out — far outside any reading error on a directly-reported
value); it gives order 4.15 against 8.00 observed; and it puts the step at 125 MHz against a
measured 60–70 MHz bracket.

**One loose number, flagged rather than smoothed:** the predicted order is 8.30 and the observed
is 8.00, a 4 % discrepancy. Not explained here.

## Scope limit: this measures EDGE PLACEMENT, not SYSTIM's increment

`f_m` is set by the granularity on which **PEROUT edges land**. It says nothing directly about the
SYSTIM counter's own increment. **If SYSTIM increments in 8 ns and PEROUT targets are only
realisable on even ticks, both statements are true simultaneously** and this measurement cannot
separate them. So the correct claim is *"PEROUT edge placement is quantised at 16 ns"*, not
*"SYSTIM's tick is 16 ns"*.

## What was actually wrong in the record, and it is not the number

`comb-phase-modulation-4400hz` records 4,460 Hz — and 4,460 Hz **is consistent with a 16 ns tick
at adj ≈ +7.4 ppm**, a different servo state. So there is one model and two servo states, exactly
as proposed.

**The error was the inference, not the measurement.** `f_m` is a function of `adj`, so a sideband
frequency **cannot determine the tick unless the adj is recorded alongside it** — and it was not.
Calling 4,460 Hz *"CONFIRMED: SYSTIM 8 ns tick quantization"* drew a hardware constant from a
measurement that underdetermines it. That is the record-the-operating-point rule: the adj *was*
the operating point, and without it the number was uninterpretable four days later.

**And ±4.46 kHz is not a constant of the hardware.** It is `f_m` at one unrecorded servo state.
Any code or rule treating it as a fixed sideband spacing is wrong whenever the adj differs — which
is most of the time, since `adj` is whatever ts2phc is doing.

## Consequence: 4.62 ns rms, but it is DETERMINISTIC

Edge placement jitter becomes **16 ns pk-pk, 4.62 ns rms** (`T/√12`) rather than 8 ns / 2.31 ns.
**The doubling is real and it does not straightforwardly double a timing floor**, because the
sawtooth is deterministic: it appears as **discrete sidebands at `M·f_m`**, not as a noise floor.
That is why a measured 2.8 ns TDEV floor
([corrected-baseline-floor](2026-09-21-which-reference-steers-the-phc.md) and the campaign records)
is compatible with 4.62 ns of sawtooth — the energy is in identifiable lines, and lines can be
modelled where noise cannot.

**What the doubling does change** is the sideband **order** at a given RF, hence how much comb
energy sits off the nominal grid and how far the received line is displaced. At 519 MHz that is
M ≈ 8 rather than 4. Anything that assumed the comb line sits on the nominal grid at UHF is
affected; anything that used the comb's *spacing* (i.e. `r_clock`) is not, because a displacement
is an intercept.

## Not settled here

- **The 4 % order discrepancy** (8.30 predicted, 8.00 observed).
- **Whether SYSTIM itself is 8 or 16 ns** — see the scope limit; needs a measurement that sees the
  counter rather than the edges.
- **Whether the comb lines ride the RF path**, which is Survey's gain-step test. If they do, my
  −38.6 dB level budget for the UHF threshold argument is what needs re-deriving — and it wants a
  **stepped** pad rather than a labelled one, which is the pad-stepping rule applied to its own
  author's arithmetic.
