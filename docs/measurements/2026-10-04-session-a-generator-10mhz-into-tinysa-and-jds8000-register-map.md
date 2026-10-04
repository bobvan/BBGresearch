# Session A, step 1: the generator's 10 MHz sine into the tinySA through the 30 dB pad; the JDS8000 register map read back

**Date** 2026-10-04, 18:20–19:00Z · **host** MadHat · **source** Koolertron GH-CJDS66-GA (JUNCTEK JDS8000-series) CH1,
sine, 10 MHz, 5.000 Vpp as displayed, output ON (Bob, from the screen; CH2 at its 10 kHz boot default) · **path** CH1 BNC →
in-line pad **labelled 30 dB** → short SMA jumper → tinySA Ultra RF in · **analyzer** tinySA4 fw v1.4-106, `tools/tinysa.py`,
internal attenuator 18 dB, RBW 10 kHz where stated · **locks** `fgen`, `tinysa` held by Caleb · **status: MEASURED**, one
sitting, after both instruments were reset (see *The reset*).

## The numbers

| measurement | result | conditions |
|---|---|---|
| fundamental | **−18.53 dBm at 10.0000 MHz** | 100 kHz span, 101 pts, RBW 10 kHz, atten 18; identical to the 1/32 dB quantum on 5 repeats (sd 0.000 dB — the *reporting resolution*, not zero noise) |
| same, other spans | −18.53 / −17.94 / −18.62 dBm | 300 kHz / 10 MHz / 99 MHz spans at RBW auto; ±0.35 dB across a 1000× span change |
| 2nd harmonic | −58.4 dBm, **−39.9 dBc** | ±150 kHz around 20 MHz, 61 pts, RBW auto (850 kHz) |
| 3rd | −65.6 dBm, −47.0 dBc | 30 MHz |
| 4th–9th | −78.7 … −68.4 dBm, −60.1 … −49.9 dBc | 40–90 MHz; floor median −96 … −99 dBm at that RBW |

**What the fundamental says.** 5 Vpp into 50 Ω is +18.0 dBm; the generator's display is the *open-circuit* amplitude, so into
50 Ω it delivers 2.5 Vpp = **+12.0 dBm**, and through a 30 dB pad the prediction is **−18.0 dBm**. Measured −18.53: the
generator's level, the pad's label and the tinySA's scale are **jointly consistent to 0.5 dB**, inside the tinySA's ±2 dB
spec and its own CAL-output offset (−0.65 dB, `2026-10-04-tinysa-ultra-self-check-cal-output.md`). ⚠ That is one number
constraining three unknowns — it does not calibrate any of them. Stepping the pad (E2, next) separates the pad from the
generator; the generator's absolute level then needs a second instrument (the X310 with a known pad, or the noise source
as a notch check) before it is a *reference*.

**What the harmonics say.** −40 dBc on the 2nd is poor for a lab generator (the family spec is typically ≤ −40 dBc at
≤ 10 MHz, so it is on spec, not good). It also puts a floor under how clean a *square* from this unit can be judged: an
even-harmonic measurement of its square wave below about −40 dBc is the generator's sine-table/DAC asymmetry, not the
PEROUT-style edge asymmetry we want to compare against. ⚠ Not separated here from the tinySA's own second-order
distortion at −36.5 dBm mixer level (input −18.5 after 18 dB); a pad-step test (fundamental −10 dB → harmonic should fall
−20 dB if the analyzer makes it, −10 dB if the source does) is E2's second job.

## The reset

Before this sitting the tinySA returned a 1–100 MHz / 450-point scan with **no 10 MHz line at all** (median −77.9 dBm,
"fundamental" −71.7 dBm at 18.4 MHz) one minute after reading −17.91 dBm on a 200 kHz span; the generator's register reads
had also gone silent (a script that read r00–r99 printed nothing, not even its summary line). Bob reset both instruments.
After the reset: the tinySA answers `version`, every span agrees to ±0.35 dB, and the generator answers every register
cleanly. **The pre-reset −17.91 dBm is noted and superseded, not averaged in** — it was taken on an instrument that
wedged within the minute. ⚠ Corrected within the hour: I first wrote that the generator's CH340 port did *not* re-enumerate across its reset, from the
`by-id` symlink's timestamp; `dmesg` shows a disconnect and re-attach 60 s apart — the symlink time was misleading. **It does
re-enumerate**, so the generator's reset cycles its USB.

**And it died again at ~19:00Z.** Between the repeatability run (18:55Z, −18.53 dBm) and the first run of the renamed driver
(~19:02Z) the generator stopped: the 10 MHz line vanished from the tinySA (−94 dBm, floor) and the serial port returned only a
truncated **echo** of each command (`:r13=0.` → `13=0.`) or garbage, never a reply. No write was sent. Both deaths so far followed
serial traffic within minutes, but two clean read sessions (r00–r09, then r10–r99) survived in between, so "any open kills it" is
false and the mechanism is open: a DTR/RTS pulse at open/close reaching the MCU (the Arduino-style reset pattern), or something
on the unit's own timer. The manual's system menu lists clear-storage, sound, brightness, language and waveform slots — no
auto-off. Test designed: Bob watches the screen while the port is opened and closed once with DTR/RTS held low, then once
with DTR asserted deliberately — make the suspected mechanism fire on purpose.

### Third death, 19:2xZ, and the control (added 19:30Z)

Bob powered the unit on (boot defaults: 10 kHz, outputs off — so the tinySA correctly saw no 10 MHz line beforehand) and
watched while the port was opened the PePPAR-Fix way (Bob's pointer; their CLAUDE.md *TICC resets on serial open*): open with
DTR **asserted** and clear `HUPCL` so DTR stays asserted across close, which makes every later open edge-free. On a TICC the
one unavoidable first edge costs a 10 s reboot. Here: no reply to any read on either open, and **the screen went dark during
the first open**. So death #3 coincides with an open that asserted and *held* DTR. ⚠ My earlier "fix" (`dtr=False` after
open) was worse than nothing on the edge model — the kernel raises DTR at open and pyserial then lowers it, two edges per
open — yet two sessions opened that way survived, and **death #2 coincided with no open at all** (last close 18:48Z, found
dead 19:02Z). So the serial link cannot be the whole mechanism, and a soft-power unit that *turns off* rather than reboots
fits "DTR is wired to the power key" (level, held) better than the Arduino reset capacitor (edge). The CH340 is powered from
the generator (it disconnects when the unit resets), so the cleared `HUPCL` does not survive a power cycle either way.

**Control running 19:30–19:50Z:** unit on, CH1 10 MHz 5 Vpp, and *no serial traffic*; the tinySA reads the 10 MHz line once
a minute. Dies → timer or fault, not us. Survives → one open with DTR asserted and held 10 s while Bob watches, then one
with DTR deasserted: the two polarities of the power-key hypothesis, each made to fire on purpose.

### The control that was run: USB UNPLUGGED, no serial possible (19:21–19:31Z)

Bob powered the unit on with the USB cable **disconnected**, CH1 10 MHz 5 Vpp enabled; the tinySA read the line once a minute:
`19:21:01Z −18.53 dBm LINE` → `19:21:53Z −93.5 dBm none`, and none through 19:30:39Z. **The 10 MHz output vanished within a
minute of power-on with nothing connected to the generator but the pad and the tinySA.** Unless Bob touched it at that moment
(asked), this falsifies every serial-link mechanism — DTR edge, DTR level, HUPCL, the power-key-on-a-modem-line hypothesis above
— as the *cause*: our opens were coincident with deaths because we opened the port shortly after every power-on, which is also
when it dies by itself. ⚠ Earlier deaths #1–#5 all fit "dies within minutes of power-on, whatever we do"; the two survivals
were sessions that happened to fall inside a longer-lived power-on (~18:40–19:00Z, the only one that lasted). Remaining
suspects are the unit's own: power supply (AC input vs the DC 5 V option), a thermal or protection shutdown, or an
auto-off setting the manual does not list. The minimal-pulse open in `jds8000.py` is harmless and stays, but it is no longer
a fix for anything observed.

**Settled 19:35Z (Bob):** he did not touch it; it is dark; and **the power key acts on RELEASE** — holding it does nothing, letting
go turns the unit off. A soft-power MCU that switches on key release turns off on any spurious release, so a dirty or marginal
power-key contact (one bounce = press + release) explains random power-offs within minutes regardless of what is connected.
Alternative: supply brown-out dropping the power latch. Discriminators left with Bob: a quick tap of the key (fatal → key is
single-bounce-fatal), and a run with both outputs disabled (survives → load/supply/thermal). **Verdict on the day's chase: the
serial link never caused a power-off**; the DTR/HUPCL work stands only as hygiene. The generator is not blocking Session A —
E2 proceeds with the PHC comb as source and the pad swapped A–B–A in the comb path (the in-situ measurement), or the tinySA's
generator into the X310; the clean square for E1b/E6b waits on a fixed switch.

**19:46–20:10Z, nothing connected (Bob, in another room): 24 min, no power-off** — against five deaths in under 20 min with
something attached. So an *attachment* is the trigger, not the unit alone; the manual has no sleep/standby/thermal shutdown
(only "Auto Power On", a boot-with-outputs-enabled option, and a factory-restore). Next: re-attach one at a time with the tinySA
watching — (1) pad + coax to the tinySA, (2) USB to MadHat with the port never opened, (3) one minimal-pulse open. Mechanism to
test if (1) kills it: a ground loop (chassis earthed via AC; MadHat's ground arriving via coax shield and USB) upsetting the
release-sensitive power-key line — discriminated by coax alone with the tinySA on battery.

### Resolution, 20:28–20:55Z: the generator stays up on an ISOLATED DC supply; serial link proven harmless; first write verified

Bob moved it to its **DC 5 V jack from an isolated USB PSU** (its AC cord unplugged), 30 dB pad to the tinySA as before. The
tinySA then saw floor for 20 min — pilot error, wrong BNC jack (second time today); line at 20:48:36Z, **−18.47/−18.97 dBm**
(the earlier AC-supply sitting read −18.53; the 0.5 dB is one tinySA quantum plus whatever the supply does to the output
stage — reproducibility set to follow). Then, each step with the watch running once a minute:

| step | time | result |
|---|---|---|
| USB plugged into MadHat, port closed | 20:50Z, 3 samples | line −18.47 dBm throughout; `ttyUSB0` enumerated |
| **one minimal-pulse open**, reads only, held 60 s | 20:52:27–20:53:29Z | clean reads (model 60, CH1 10 MHz/5000 mV, CH2 10 kHz); line present during the hold |
| **first write**: r13 `010010000000,1` (10.010 MHz) | 20:54:00Z | reply `:ok`; read-back exact; **tinySA line moved to 10.008 MHz** (2 kHz bins) at 20:54:44Z; reverted, read-back `010000000000,1` |

**So:** every one of the five power-offs happened with the unit on its **built-in AC supply**, including the one with nothing
attached but the pad and the one with USB unplugged; it ran 24 min alone in another room on AC, and has run since 20:36Z on
the isolated DC supply through every stimulus that previously coincided with a death. The serial link — open, DTR level or
edge, HUPCL, reads, now a write — is exonerated by direct test. What remains is **the AC path**: a ground loop (chassis earthed
via the AC cord, MadHat's ground arriving over the coax shield and USB) or the internal AC supply itself, upsetting a power
key that acts on *release*. Not separated further today; **operating rule: run it from the isolated DC supply.** The
minimal-pulse open stays as hygiene. r13 is the only register with a verified write; the frequency field is 12 digits in mHz
and the trailing flag was simply carried (`,1`) — its meaning is still open. ⚠ Bob reports the display showing 10.000000000 MHz after
the revert; whether it showed 10.010 during the 70 s window is not yet established — if it did not, **the screen does not refresh on
serial writes** and the register read-back plus the analyzer are the only witnesses to a programmed state. Repeated 20:58:18–20:58:38Z with Bob watching:
the display showed **10.010** — and still showed 10.010 at 20:59Z, after the revert, while r13 read `010000000000,1` and the tinySA
put the output at 10.0000 MHz. **The display is a STALE witness after serial writes**: it caught one write and missed the next.
Rule: after programming, the register read-back and the analyzer are the witnesses, not the screen; a screen that disagrees with
both is expected. Bob (21:30Z): the display DID move to 10.010 at the write — so it updates on serial writes, but did not catch the revert 20 s later. Net: updates, not reliably on every write; read-back and analyzer remain the witnesses.

### Reproducibility across the supply change and 2.5 h (21:02Z, DC supply, same path, same settings)

| | AC sitting 18:4xZ | DC sitting 21:02Z | Δ |
|---|---|---|---|
| fundamental, 5 reps, RBW 10 kHz, atten 18 | −18.53 dBm, spread 0.00 | **−18.47 dBm, spread 0.00** | +0.06 dB = two 1/32 dB quanta |
| 2nd / 3rd harmonic | −39.9 / −47.0 dBc | −39.4 / −46.0 dBc | +0.5 / +1.0 dB |
| 4th–9th | −60.1 … −49.9 dBc | −56.6 … −49.9 dBc | within ±2 dB; n = 4 moved +3.5 (both readings near −75 dBm, RBW 850 kHz) |

Level reproducible to 0.06 dB across a supply change and 2.5 h; low harmonics to ~1 dB; weak high ones to a few dB. That is the
resolution E2's A–B–A pad measurements inherit from the source + analyzer pair. The 30-min watch 20:36–21:06Z held the line at
−18.47 dBm on 16 of 16 samples once the right BNC was connected (one −18.97 sample during the deliberate 10.010 MHz write — the
line sat between bins).

### Square, pulse and triangle from the RF — waveform codes and the duty register settled (21:10–21:25Z, Bob away, DC supply)

Every write read back `:ok`; the tinySA ladder (±150 kHz windows, RBW auto 850 kHz, atten 18) is the witness. Predictions were
written before the scans: a duty-`d` rectangular wave has harmonic `n` at `|sin(πnd)|/(n·|sin(πd)|)` relative to its fundamental.

| r11 | r19 | fundamental | what the ladder says | verdict |
|---|---|---|---|---|
| 1 | 5000 | **−16.47 dBm, +2.0 dB over the sine** (+2.1 predicted) | odd: 3rd −10.5 / 5th −15.8 / 7th −21.5 / 9th −30.2 dBc vs 1/n −9.5 / −14.0 / −16.9 / −19.1 — the excess (1.0 → 1.8 → 4.6 → 11.1 dB, 30 → 90 MHz) is the generator's output filter above ~60 MHz, not a comb property; evens **−37 … −44 dBc** | **square**, fixed 50 % |
| 1 | 4000 | unchanged | **nothing moved** — evens −36, 3rd −10.5, 5th −15.8 | duty does not apply to square (manual §6: sine and square cannot adjust duty) |
| 3 | 4000 | −19.97 dBm | 3rd −21.0, 5th −29.8 dBc vs 1/n² −19.1, −28.0; evens −40 … −54 | **triangle**; duty ignored |
| **2** | **4000** | −16.97 dBm | 2nd −11.4 / 3rd −14.0 / 4th −13.6 / 6th −17.9 dBc vs −10.2 / −13.7 / −12.0 / −15.6 predicted for 40 %; **5th −37.8 dBc — the predicted NULL** (it read −15.8 at 50 %) | **pulse, and r19 is its duty in 0.01 %** |

So the waveform codes follow the family convention after all — **0 sine, 1 square, 2 pulse, 3 triangle** — and `r19` (CH1) is
duty, effective on pulse only. Two independent reads of the generator's **edge asymmetry** fall out: the square's even
harmonics at −37 dBc give `|sin(πe)| = 0.0143` → e ≈ 0.45 % → **~450 ps** at the 100 ns period; the pulse's 5th-harmonic
null residual gives a realized duty of 40.00 ± 0.39 % → **~390 ps**. Same quantity, two methods, ~15 % apart — neither yet
separated from analyzer distortion (the pad-step does that), and both of the same order as the PEROUT's δ ≈ 212 ps, which
is the comparison E1b/E6b exist to make. Reverted to sine 50 %: −18.97 dBm at 9.998 MHz (off-bin scalloping of the same line).

## The JDS8000 register map, read-only

`:rNN=0.` on r00–r99, raw replies saved (`~/combprove/jds8000-regs-10MHz-5Vpp-20261004T184834Z.json` on MadHat). Against
the screen showing CH1 10 MHz / 5.000 Vpp and CH2 at the 10 kHz boot default:

| reg | reply | reading | status |
|---|---|---|---|
| r00 / r01 / r02 | `60` / `2280600010` / `0200,0210,0288` | model code / serial / firmware triple | identity, as on first contact |
| r10 | `1,1` | output enable CH1,CH2 | **INFERRED** (family convention) — Bob's CH1 key toggle will settle it |
| r11 / r12 | `000` / `000` | waveform CH1 / CH2: **0 sine, 1 square, 2 pulse, 3 triangle** | **RF-verified 21:10–21:25Z** (write + ladder) |
| r13 | `010000000000,1` | CH1 frequency: 12 digits in **mHz** → 10,000,000,000 mHz = **10 MHz** | **matches the screen** |
| r14 | `000010000000,0` | CH2: 10,000,000 mHz = **10 kHz** | **matches the boot default** |
| r15 / r16 | `05000` / `05000` | amplitude in mV → **5.000 Vpp** | **matches the screen** |
| r17 / r18 | `1000` / `1000` | offset, 1000 = 0 V (family +1000 convention) | inferred |
| r19 / r20 | `5000` / `5000` | duty 50.00 % (0.01 % units), **effective on pulse only** | **r19 RF-verified** (5th-harmonic null at 4000); r20 inferred |
| r21 / r22 | `00000` | phase | inferred |
| r24–r33, r40–r74, r80–r86 | various | system / modulation / sweep / burst / counter | unknown; r97 is a 32-entry table that looks like a calibration table |

So the map is **the JDS6600 map shifted down by ten** (enable 20→10, waveform 21/22→11/12, frequency 23/24→13/14,
amplitude 25/26→15/16, offset 27/28→17/18, duty 29/30→19/20, phase 31→21/22). That explains the first-contact failure:
writes aimed at JDS6600 r20–r31 landed on this unit's **duty, phase and system registers**, and the unit then appeared to
power off. The frequency field's trailing flag (`,1` at 10 MHz, `,0` at 10 kHz) is not yet understood — it is not needed
to read the frequency, which is unambiguous in mHz. **Writes remain unverified**; `tools/jds8000.py` (renamed from
`jds6600.py`) gates them behind `allow_writes=True` and reads only by default.

## Next in Session A

E2 with the generator (on the isolated DC supply) as source: each pad and jumper A–B–A against the bare jumper at 10 MHz, plus the pad-step
distortion test; the noise source as a continuity/notch check; then the amplitude and waveform writes verified the same way as r13 (first *guarded* write done) (CH1 frequency to 10.001 MHz, read back, confirm on
the tinySA) to validate the write path before any scripted sweep.
