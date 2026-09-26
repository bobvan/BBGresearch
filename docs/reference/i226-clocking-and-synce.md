# i226 clocking: ONE crystal, XTAL1 capped at 2 V, and no SyncE

**Sourced from the public Intel I225/I226 datasheet (59 pp) plus the archived `igc` 6.12 source,
2026-09-04.** Graduated from memory 2026-09-25. The recollection that the part has *two* crystals — one
for the PHY, one for the PHC — is **not** what the datasheet says.

## Clocking, as documented

| clock | pins | source | feeds |
|---|---|---|---|
| **25 MHz crystal** | 40 `XTAL_OUT` / 41 `XTAL_IN` | local | Ethernet PHY **and** the PTP timebase |
| 100 MHz differential | 21/22 `PE_CLK_P/N` | host PCIe | PCIe SerDes |

Crystal spec: 25 MHz fundamental, **±30 ppm initial, ±30 ppm over 0–70 °C**, 18 pF load, ESR ≤ 60 Ω. An
OCXO beats this by orders of magnitude — the PHY will not object.

## Driving XTAL1 externally: plausible, undocumented, and capped at 2 V

The pin description is prescriptive — *a crystal must be connected between XTAL1 and XTAL2* — and Intel
documents **no external-clock mode.** But the recommended-operating-conditions table lists **XTAL1 input
voltage, −0.3 to 2 V**, which a pure crystal circuit would never need. That is evidence external drive is
contemplated.

> **Hard consequence: a standard 3.3 V CMOS oscillator EXCEEDS the recommended maximum.** Use a 1.8 V CMOS
> part, a clipped-sine OCXO, or AC-couple and attenuate to ≤ 2 V p-p. **Prototype before designing in.**

## SyncE is not on this part — but the effect is available anyway

- **"SyncE" / "Synchronous Ethernet" appears nowhere** in the 59-page datasheet. No recovered-clock output,
  no clock output pin.
- The `igc` driver has **zero SyncE or DPLL hooks** — no `synce`, `dpll`, `recovered_clock` or `clkout`.

**The single-crystal finding inverts the question into a better answer.** The PHY clock and the PHC are
*already* coherent — same crystal. What separates them is that `adjfine()` steers **TIMINCA**, a *numeric*
increment: the PHC's rate diverges from the PHY's by exactly the correction, and **the physical line rate
never moves.**

So **disciplining the 25 MHz itself** (OCXO + DAC) instead of only steering TIMINCA makes the Ethernet line
rate GPS-traceable too — the transmit half of SyncE, without SyncE.

**Limits:** it makes the i226 a frequency **source**, never a SyncE **slave** (there is no recovered-clock
input path). No ESMC/SSM, so no quality-level traceability. And it only helps downstream gear that actually
recovers the RX clock — an ordinary NIC uses elastic buffers and ignores line rate.

## Other pinout and register notes

- SDP1/SDP2 are multiplexed with JTAG (`JTAG_TDI_SDP1` pin 19, `JTAG_TMS_SDP2` pin 17); SDP0 is pin 15.
  NVM `SDP_MODE` can alternatively map SDP0–2 onto the three LED pins.
- `adjfine` LSB confirmed **0.073 ppb**.
- **`max_adj = 62499999` ppb = 62,500 ppm (6.25 %) — NOT 62.5 ppm.** Unit error corrected 2026-09-19 by
  measurement; the wrong reading made a reachable operating point look unreachable.

## Status

**SyncE abandoned 2026-09-04** at Bob's direction ("give up on SyncE, it was a longshot"). The
disciplined-crystal route above is **not** being pursued and the PHC reference free-runs instead. **The
clocking facts remain correct and still govern the oscillator interface.**
