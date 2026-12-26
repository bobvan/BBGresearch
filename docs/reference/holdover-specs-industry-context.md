# How commercial GNSS network clocks state holdover (industry context, 2026-10-18)

**Caleb, 2026-10-18. Requested by Bob as industry context for the crystal-spec document for Hardy's HAT.** These are
rack-mount GPS clocks serving NTP and PTP. The page records how each vendor phrases holdover: duration, error and
oscillator class. Every vendor figure is the **vendor's claim, read from a datasheet or a search summary. None was
measured here.**
Tags: **[V]** vendor page read directly; **[S]** from a search-engine summary of a vendor or reseller page, which could
not be opened; **[D]** derived here. Microchip's own site returned 403, as it did for Hardy on 2026-10-11.

Companion page: `indoor-holdover-clock-survey.md` (Hardy, 2026-10-11) asks which box to buy for indoor holdover, ranked
on PTP inputs and voting. This page does not repeat it, but borrows its Microchip TimeProvider figures.

## Three ways the industry phrases holdover

| phrasing | example | used by |
|---|---|---|
| **error after a fixed duration** | ±10 µs after 1 day | Meinberg, Microchip SyncServer, Safran, Timebeat |
| **duration to a fixed error** | 1.5 µs reached at 16.5 h | Microchip TimeProvider 4100/4500 (telecom) |
| **drift per year** | ±0.25 s/yr | Masterclock |

The 1.5 µs threshold is the telecom grandmaster budget (ITU-T G.8272 lineage), which is why it recurs as the fixed
error in telecom products [D].

## Vendor figures

### Meinberg LANTIME: oscillator table [V]

Conditions, quoted: *"only valid for a constant ambient temperature! A minimum time of 24 hours of GPS-syncronicity is
required before free run starts."*

| oscillator | ADEV τ=1 s | frequency, free run 1 day | **time, free run 1 day** | time, free run 1 yr | temperature drift |
|---|---|---|---|---|---|
| TCXO | 2·10⁻⁹ | ±1·10⁻⁷ | **±4.3 ms** | ±16 s | ±1·10⁻⁶ (−20…70 °C) |
| OCXO LQ | 1·10⁻⁹ | ±2·10⁻⁸ | **±865 µs** | ±6.3 s | ±2·10⁻⁷ (0…60 °C) |
| OCXO SQ | 5·10⁻¹⁰ | ±5·10⁻⁹ | **±65 µs** | ±4.7 s | ±1·10⁻⁷ (−10…70 °C) |
| OCXO HQ | 5·10⁻¹² | ±5·10⁻¹⁰ | **±10 µs** | ±788 ms | ±1·10⁻⁸ (5…70 °C) |
| OCXO DHQ | 2·10⁻¹² | ±1·10⁻¹⁰ | **±4.5 µs** | ±158 ms | ±2·10⁻¹⁰ (5…70 °C) |
| Rubidium | 2·10⁻¹¹ | ±1·10⁻¹¹ | **±800 ns** | ±8 ms | ±6·10⁻¹⁰ (−25…70 °C) |

**[D] The time column is not one formula applied to the frequency column.** A linear walk from zero to the 1-day
frequency offset, ½·y·t, reproduces TCXO (4.3 ms), LQ (864 µs) and DHQ (4.3 µs). It gives 216 µs for SQ against 65,
22 µs for HQ against 10, and 0.43 µs for Rb against 0.8. So the rows rest on different assumptions, and a reader cannot
rescale them to another duration.

**Meinberg's holdover guide [V]** (blog, 2024-04-29) works a requirement of *within 5 µs for at least 4 h* from
x(t) = x₀ + y₀t + Dt²/2 + E(t), and says the aging term dominates long holdovers.
- Temperature-controlled room: SQ 6.2 µs (fails), HQ 0.67 µs, Rb 76 ns.
- Uncontrolled temperature: *"assume that immediately after going into holdover you also get a large temperature
  change."* In that case the guide says even rubidium falls short and only the double-oven DHQ meets 5 µs.
- **This is the only vendor treatment of a temperature step found.** It is the same physics as this project's fan-edge
  finding (`pi-fan-cycles-the-nic-crystal`): the dominant holdover error is a temperature event, not aging.

### Microchip (ex-Symmetricom)

- **SyncServer S600 [S]:** OCXO upgrade about 25 µs over the first day. Rubidium upgrade under 1 µs for the first 24 h and
  under 3 µs after three days. The base oscillator's figure was not found. Its locked accuracy is quoted as under 15 ns RMS
  to UTC.
- **SyncServer S650 [S]:** OCXO and rubidium upgrades are offered. Its own holdover figures were not reached (403).
- **TimeProvider 4100/4500** (from Hardy's survey, read in a datasheet): time to reach 1.5 µs is OCXO 16.5 h, Super OCXO
  52 h, Rb 4.3 days.

### Safran (ex-Orolia) VersaSync [S]

1 PPS drift in holdover:
- OCXO: 3 µs at 4 h, 40 µs at 24 h.
- High-performance OCXO: 2.8 µs at 4 h, 30 µs at 24 h.
- An mRO-50 miniature rubidium is the holdover option.

**It is the only vendor found that quotes a time error at hours.** SecureSync offers TCXO, OCXO, low-phase-noise OCXO,
Rb and low-phase-noise Rb.

### Timebeat (OCP-TAP Time Card) [S]

- Rakon OCXO (0.5 ppb): 1.5 µs or less over 24 h, *at 4 °C of external temperature variation*. It is the only vendor
  figure found that names a temperature swing rather than assuming none.
- Microchip miniature-rubidium options: SA53 under 300 ns per 24 h, SA55 under 200 ns per 24 h.

### Masterclock GMR5000 [V/S]

Quoted per year, with no conditions:
- TCXO (standard): ±3 s/yr [S].
- OCXO: ±0.25 s/yr [V].
- Rubidium: ±1 ms/yr. The same datasheet also says ±0.25 ms/yr [V].

## What this means for the crystal spec [D]

1. **No vendor states holdover where we need it.** Our budget is 20 ns RMS over 5–60 min. The shortest vendor point
   found is 4 h, and the smallest error figure is 76 ns (Rb, computed). Everything else is µs to ms, at 1 day or 1 year.
   The industry sizes holdover for **"no reference for hours to days"**. BBG sizes it for **"bridge to the next broadcast
   re-observation"**, so commercial figures cannot be used as a spec line for us. They place our numbers in context only.
2. **Industry ladder, by class:** TCXO → OCXO LQ/SQ → OCXO HQ → double-oven OCXO → Rb.
   - TCXO holdover is quoted only in ms/day or s/yr. **No vendor presents a TCXO as a holdover product.**
   - That fits charter v1.0: a TCXO is adequate for BBG *because broadcast transfer replaces holdover*, not because a
     TCXO holds over well.
3. **Temperature is the unspoken condition.** Meinberg's table assumes constant temperature, Timebeat allows 4 °C, and
   Masterclock states nothing. Meinberg's own guide says a temperature step at the start of holdover is the worst case.
   **Our spec should state its temperature condition in the line itself**, including the fan-edge step, as no vendor
   table does.
4. **Placement of our measured numbers.** *Amended 2026-10-18 after the lead's review; the original text is kept below.*
   There are two different quantities here. Keep them in separate sentences.
   - **The oscillator alone.** This is the like-for-like comparison with the vendor rows, which are an oscillator coasting
     with no input. The figure is the **oracle hold**: the rms left by the best single constant frequency over the window.
     For the i210's board crystal (XO) at 2 h it is **20.7 µs on MadHat and 184 µs on NewHat**, from the time-transfer
     campaign's tt0005 windows on 10-16.
     - That is **worse than every OCXO figure found**: Meinberg's computed SQ gives 6.2 µs at 4 h, and VersaSync's OCXO
       3 µs at 4 h.
     - This is as expected for an XO. No vendor quotes a TCXO or XO at hours, so there is no closer row to compare with.
   - **Broadcast-aided.** This is what the transfer adds, and no vendor row is comparable, because it is
     network-GNSS time transfer and not an oscillator coasting. SPEC LINE v3 measured bbgld in HOLDOVER steered by
     duty-cycled broadcast: **0.79 µs rms on MadHat and 1.18 µs on NewHat at 2 h**.
     - That is 26× and 156× better than the oracle hold.
     - It is still about 40× and 59× over the 20 ns target.
     - The cells are from the time-transfer campaign, not the 10-18 holdover replay: MadHat tt0005 is Caleb's, NewHat
       tt0005 the lead's.
   - **Conditions.** MadHat's NIC was foamed (from 10-15). NewHat's fan was cycling.

   > *Original text of point 4 (2026-10-18), in error:* "The SPEC LINE v3 is 2 h at 0.79 µs on MadHat and 1.18 µs on
   > NewHat (26× and 156× over 20 ns, from the lead's holdover replay). That is on the i210's plain board crystal (XO),
   > measured in the field with the fan cycling. It falls between Meinberg's computed SQ (6.2 µs) and HQ (0.67 µs) at
   > 4 h, at half the duration. It is in the range of VersaSync's OCXO (3 µs at 4 h)."
   >
   > It had four errors:
   > 1. **Source.** The numbers are from the time-transfer campaign, not the holdover replay. The replay gives 50 / 86 ns
   >    rms continuous and 0.62 / 4.6 µs duty-cycled.
   > 2. **Ratio base.** 26× and 156× are against the oracle hold, not against 20 ns.
   > 3. **Category error, the one that matters.** It placed a broadcast-aided figure among oscillator-only rows. That made
   >    the bare XO look like an OCXO.
   > 4. **Conditions.** "Fan cycling" was true of NewHat only.

5. **Phrasing to adopt:** state *error after duration, with the temperature condition named*, at several durations
   (5, 15, 60 min, 2 h). Do not quote a single 24 h figure. The duration-to-fixed-error form (TimeProvider) is the natural
   second form for us: *time to reach 20 ns*.

## Sources

- Meinberg oscillator options: https://meinberg-usa.com/products/oscillators/oszillator-option-list.htm and
  https://www.meinbergglobal.com/download/docs/other/oscillator-options-en.pdf
- Meinberg, "How to pick an oscillator for holdover":
  https://blog.meinbergglobal.com/2024/04/29/how-to-pick-an-oscillator-for-holdover
- Microchip SyncServer S600: https://www.microchip.com/en-us/products/clock-and-timing/systems/enterprise-network-time-servers/syncserver-s600 ;
  reseller pages https://www.ccontrols.ch/ch_en/syncserver-s600-ocxo.html , https://www.ccontrols.ch/ch_en/syncserver-s600-rubidium.html
- Microchip SyncServer S650: https://www.microchip.com/en-us/products/clock-and-timing/systems/gnss-timing-instruments/syncserver-s650
- Safran VersaSync: https://safran-navigation-timing.com/product/versasync-master-clock/ ;
  https://safran-navigation-timing.com/wp-content/uploads/2023/02/SAFRAN_VersaSync-with-mRO-50-option_Datasheet_7-3-2024_US.pdf
- Timebeat OCP-TAP Time Card: https://timebeat.app/hardware/ocp-tap-timecard ; https://store.timebeat.app/products/ocp-tap-timecard
- Masterclock GMR5000: https://www.masterclock.com/masterclock-gmr-5000.html ;
  https://www.masterclock.com/cmss_files/attachmentlibrary/Datasheets/NTP-Series-Data-Sheets--Updated-1-11.22%29/GMR5000-Data-Sheet-2023.pdf
