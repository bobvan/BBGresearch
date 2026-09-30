# NewHat's RTC works, and the two-leg watermark fixes MF but loses UHF entirely

**2026-09-30, NewHat, after Bob fitted a Pi 5 RTC coin cell and rebuilt the injector as two legs
split from SDP1.** Confidence: **measured** throughout; the one open item is which pad values were
fitted, which is Bob's to state.

## 1. ~~The RTC fixes the 15-day boot seed at its source ✅~~ — **NOT ESTABLISHED, retracted 2026-09-30 19:0xZ**

> ⚠ **The RTC that held time across both boots below was the Pi 5's OWN INTERNAL RTC, running off
> the 3.3 V rail because mains was never removed. The DS3231 Bob fitted was not in the path at
> all — and could not have been.** Measured the same evening:
>
> | check | reading |
> |---|---|
> | `config.txt` I2C | **`#dtparam=i2c_arm=on` — commented out.** I2C disabled |
> | `/dev/i2c-*` | **none existed** |
> | `dtoverlay=i2c-rtc,ds3231` | **absent** |
> | `i2c-tools` | not installed |
> | `/sys/class/rtc/` | **`rtc0 = rpi-rtc` only.** No DS3231 anywhere in the system |
> | Pi 5 internal RTC backup cell (PMIC `BATT_V`) | **0.000 V** — nothing fitted to header J5 |
>
> So the mechanism credited below was absent, while the observable it was credited with — the RTC
> holding time across a reboot — was real. **Both boots were WARM.** A warm reboot never removes
> power from the internal RTC, so it holds time with no battery at all, which is exactly why the
> test passed and exactly why it says nothing about a cold boot. **The conclusion "closed at its
> cause" is withdrawn; the cause is untested.**
>
> **This is the same error class as the `Rtl(gain=None)` retraction two days earlier and as
> `t0_secs`-as-GPS-time: a value that EXISTS is not a value that is REFERENCED.** The date in
> `dmesg` was genuine; what produced it was not what I said. And it failed in the dangerous
> direction — it declared a deployment blocker closed, which stops the investigation. The test
> that separates the two is the complete power-off Bob asked for, which is why he asked for it.
>
> **And the fallback is worse than assumed:** `/var/lib/systemd/timesync/clock` is still
> **frozen at 2026-09-14 15:44:39, size 0**, 16 days stale — because this host runs `ntpsec` and
> nothing updates `systemd-timesyncd`'s file. A cold boot with no working RTC therefore restores
> to **2026-09-14**, reproducing the original 15-day-stale PHC rather than a 1970 that would at
> least be obvious.
>
> **State as of 19:05Z, measured:** I2C enabled (`dtparam=i2c_arm=on`, `i2c-dev` in
> `/etc/modules`), `i2c-tools` installed, `dtoverlay=i2c-rtc,ds3231` added. The DS3231 **answers
> at 0x68 on bus 1** and now reads **`UU`** (claimed by `rtc-ds1307`), bound as **`rtc1`**;
> on-chip temperature register read confirms a DS3231 rather than a DS1307. **No 0x57**, so the
> board carries no AT24C32 and is not a ZS-042. `dtparam=rtc=off` is deliberately NOT yet set —
> setting it before the chip was proven to answer would have left the host with no RTC at all
> (*correct end state, dangerous interval*). Two `config.txt` backups kept.
>
> ⚠ **Negative control worth recording:** buses 13 and 14 (HDMI DDC, nothing plugged in) report a
> device at **every** address, while bus 1 reports exactly one. A uniformly-populated scan is a
> floating bus, not a populated one — the same tell as an unwired ADC pin reading a dead constant
> at every tune. The *structure* of the scan is the evidence, never a hit on its own.

### The original claim, kept as the record

Two boots, as the verification needs — the first after fitting has an unwritten RTC, so a
single-boot check would pass falsely.

| | first boot 17:12Z | **second boot, after `hwclock -w`** |
|---|---|---|
| kernel | `rpi_rtc: setting system clock to 1970-01-01T00:00:12` | **`setting system clock to 2026-09-30T17:12:04 UTC`** |
| PHC seed (`added PHC on eth1`) | from the frozen Sep-14 restore file | **from the RTC** |
| PHC − REALTIME | −1,313,671 s (15.2 d) | **−0.001 s** |

`util-linux-extra` installed for `hwclock`; written with `hwclock -w --utc` from a clock ntpsec had
stepped, read back at **RTC − system = 0 s**. **The failure mode documented on 09-28 and reproduced
on 09-30 is closed at its cause.** All four pins came up `0 0` as a real reboot should.

## 2. The NTS gate held the PHC step, correctly

`bbg-startup` refused to step: ntpsec had **not** declared `synchronized` (a ~500 ms offset it was
still slewing, peers at reach 317). That is the gate doing its job — Bob's rule is that the RTC must
be checked skeptically, and an unsynchronized clock is not a source to step from. **The PHC is
therefore still at `adj = 0`, not on TAI.** It needs either more ntpsec time or a deliberate step.

## 2b. WHERE THE PPS GOES — answered by Bob 2026-09-30 22:1xZ, previously UNRECORDED

This page originally described only SDP1's split and said nothing about SDP0, and `grep -iE
'SDP0|PPS'` over it returned **zero hits** — so for several hours the watermark's coarse component
had no recorded path at all. Bob, verbatim:

> "PPS from SDP0 goes directly into a resistive combiner also fed by a 20 dB pad after a resistive
> splitter on SDP1. The result then goes to another combiner also fed by the antenna."

The 20 dB pad is the **L leg**, so:

| dongle | leg | comb | PPS | antenna |
|---|---|---|---|---|
| **BBG0** | L | SDP1 → splitter → **20 dB pad** | **SDP0 CABLED, NO PAD** | VHF whip (72 cm) |
| **NESDR1** | U | SDP1 → splitter → **3 dB pad** | **none by design** | UHF whip (14.4 cm) |

**So the U leg is COMB-ONLY.** ⚠ And the PPS now has **no pad at all**, where the 09-26 chain had
`SDP0 1 Hz PPS --[3 dB pad]--`; it drives the L leg **3 dB harder** than any pre-rebuild figure
assumed. Record that beside any δ or even/odd result, since SDP0's output stage is the nonlinear
element in the comb path and its drive level is part of the operating point.

**This resolves the lead's RULE 1 levels rather than conflicting with them.** He measured PPS
present on BOTH dongles and explicitly refused to read that as topology, listing "cabled to one,
both, or neither-plus-coupling" as all consistent. Bob's answer picks the first, and the
**magnitudes support it**: BBG0 +29.6/+35.1 dB (cabled) against NESDR1 +21.8/+14.4 dB — 8 to 21 dB
lower, which is what coupling through the shared resistive splitter should look like. A hedge that
later resolves in favour of the mechanism it declined to assume is the right shape.

## 3. Both legs are connected, and the comb is strong at HF on both

| dongle | leg | 10 MHz comb on/mid | over band median |
|---|---|---|---|
| BBG0 (72 cm whip) | L | **+15.6 to +16.3 dB** | +32.7 to +33.1 |
| NESDR1 (14.4 cm whip) | U | **+18.1 to +18.2 dB** | +36.0 to +36.2 |

## 4. MF: BBG0 is FIXED, NESDR1 is railed by its own leg's comb

Comb toggled driven→driven (32 kHz ↔ 1 Hz on SDP1), 1 MHz, `direct=2`:

| dongle | comb | ADC peak | clip % | vs before the rebuild |
|---|---|---|---|---|
| BBG0 | 32 kHz | 0.618 | **0.000** | was 1.204 / **0.473** — **FIXED** |
| BBG0 | 1 Hz | 1.124 | 0.000 | (see caveat) |
| NESDR1 | 32 kHz | 1.4142 | **19.20** | was 1.4142 / 22.92 — still railed |
| NESDR1 | 1 Hz | 1.158 | 0.001 | antenna alone, unchanged |

**BBG0's MF clipping is gone** — the 20 dB pad achieved exactly what it was chosen for, and the
survey's AM rows on BBG0 become usable for the first time. **NESDR1's MF is railed by the comb**
(19.2 % with it on, 0.001 % with it off), so its leg carries far less pad.

⚠ **Caveat on the control at MF:** the 1 Hz arm reads a *higher* ADC peak than the 32 kHz arm on
BBG0 (1.124 vs 0.618) with clip 0.000 in both. A 1 Hz square wave's edges are broadband transients
and two land per second, so a 0.128 s capture catches one ~26 % of the time and the *peak* statistic
reports the transient. **At MF the driven→driven control must be judged on clip fraction, not peak** —
peak answers "did it clip", and here it is answering about a transient instead.

## 5. ⚠ UHF COMB IS ABSENT ON BOTH LEGS — the design's main purpose is not met

| dongle | 519 MHz comb on/mid | pilot over median | ADC peak | gains tried |
|---|---|---|---|---|
| NESDR1 (U) | **+0.05 / +0.27 / +0.28** | **+50.2** | 0.37 at 25.4 dB | 25.4 / 37.2 / 49.6 |
| BBG0 (L) | **+0.10 / +0.49** | +52.9 | 0.12 | 25.4 |

The antenna path is plainly alive — the ATSC pilot is **+50 dB over the band median** on both — and a
**desense check clears the MF flood**: switching the comb 32 kHz → 1 Hz moves the pilot by only −0.4 dB
(NESDR1) and −1.6 dB (BBG0), so the UHF front end is not compressed. **The comb is simply too weak,
not suppressed.** Before the rebuild the same tune gave a 5.6 dB fold on BBG0 and 8.0 on NESDR1.

⚠ **First verdicts at UHF were my own measurement fault and are retracted:** I probed with
`Rtl(gain=None)`, which sets *manual* gain mode without setting a gain, so the tuner sat at **0.0 dB**
of 29 steps to 49.6. ADC peak 0.023 was the tell and I nearly reported it as a chain failure. The
verdicts above are at explicit gain, with the pilot as the antenna-liveness control.

### The frequency sweep says the 1/f envelope is the whole story — there is no extra low-pass

Comb over band median against the 1/f prediction anchored at 10 MHz:

| tune | NESDR1 measured | 1/f expects | BBG0 measured | 1/f expects |
|---|---|---|---|---|
| 10 MHz | +36.0 | reference | +32.7 | reference |
| 90 MHz | +17.6 | +16.9 | +6.7 (ADC peak **1.39 — clipping**) | +13.6 |
| 175 MHz | +12.4 | +11.1 | +9.2 | +7.9 |
| 519 MHz | +7.8 | +1.7 | +8.7 | −1.6 |

Where nothing is clipping the measured levels **track 1/f within ~1.5 dB**. At 519 MHz the residual
+8 dB over median is ATSC payload, not comb — which is why the discriminant is 0 while the
"over median" figure looks non-zero. **So the comb's UHF delivery is set by the 1/f envelope and the
payload floor, and neither is a pad problem.**

## 6. The structural conclusion: pad cannot buy UHF comb on a whip

NESDR1's leg already **rails an 8-bit ADC at MF** and *still* delivers no detectable UHF comb. The
comb's power is concentrated at low frequency (1/f, measured flat to 0.35 dB over 11:1), so reducing
attenuation floods MF roughly 34 dB before it lifts UHF by anything useful, and the ADC's ~48 dB of
dynamic range cannot span that tilt with broadcast signals also present.

**My own 09-30 recommendation — 3 dB on the U leg for "+7 dB at UHF" — was wrong, and this is why.**
It treated the constraint as attenuation when it is *spectral tilt against dynamic range*.

**The fix is spectral shaping, not attenuation: the U leg needs a high-pass or UHF band-pass**, which
removes the MF content that rails the converter and lets the pad come down so UHF actually rises. A
high-pass has already been characterised on this bench
(`2026-09-16-highpass-filter-measured.md`), and the pad trade at UHF was measured on 09-17/09-18.

## Open — Bob's to state

**Which pad values were fitted on each leg.** The measurements bound the difference (NESDR1's leg
rails MF where BBG0's reads 0.618 peak, so ≥7 dB apart and probably more) but are inconsistent with a
clean 3/20 split: at 10 MHz NESDR1's comb is only **3.3 dB** above BBG0's where 17 dB would be
expected, and part of that is NESDR1's own noise floor sitting 4–6 dB higher. Until the fitted values
are known, the per-leg budget cannot be closed.
