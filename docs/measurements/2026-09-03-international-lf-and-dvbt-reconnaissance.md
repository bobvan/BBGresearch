# Outside the US: LF measured remotely, eLoran found on air, and why European DVB-T is easier but less independent

*Graduated 2026-09-25 from `vlf-europe-measured` and `bbg-outside-us-signals`, carrying their
figures. Measurements 2026-09-03 via public KiwiSDRs; the DVB-T analysis is desk research.*

## 1 · Remote reconnaissance works for LF, and cannot work for VHF/UHF

**KiwiSDR is 10 kHz – 30 MHz** (32 MHz max; a 66.67 MHz ADC clock aliases above 30), 14-bit,
hundreds of public receivers searchable by location — **so it covers WWVB 60 kHz, MSF 60 kHz and
DCF77 77.5 kHz.** Real remote reconnaissance of LF presence and rough strength, free, today.

**VHF TV starts at 174 MHz and UHF at 470 MHz — an order of magnitude out of band.** A few
operators fit downconverters and one experimental 75–500 MHz receiver exists, but there is no
network to survey with. ⚠ **And even with coverage it would not work: WebSDR delivers demodulated,
resampled audio over the Internet. Resampling destroys carrier phase**, and a DVB-T pilot survey
needs ~8 MHz of coherent I/Q against a local reference.

**What CAN be determined remotely** — the same split found in Chicago: geometry, HDOP, frequency
plan and SFN/MFN structure, from Ofcom / Bundesnetzagentur registries, wohnort.org (DAB ensembles),
satbroadcasts.com, ukfree.tv. **Only phase stability needs local hardware** — and recall that SNR
did not predict oscillator quality in Chicago.

### The method that worked

KiwiSDR's **S-meter in the SND websocket stream** gives a direct dBm reading at a tuned frequency —
far more useful than the waterfall, which at zoom 0 has ~29 kHz bins and cannot resolve 60 kHz from
DC. Connect `ws://host:port/kiwi/<ts>/SND`, send `SET auth t=kiwi p=`, then
`SET mod=iq low_cut=-150 high_cut=150 freq=<kHz>`; SND frames carry a 16-bit S-meter at bytes 8:10,
`dBm = (raw & 0x0FFF)/10 − 127`. Receiver list at `http://rx.linkfanel.net/kiwisdr_com.js` (860
records, live). ⚠ **Only directly-hosted receivers work** — `*.proxy.kiwisdr.com` blocks plain
HTTP/WS.

## 2 · LF measured: DCF77 and MSF are both strong, and both metros hear both

Geometry confirmed against real coordinates: **DCF77 Mainflingen → Frankfurt 26 km · MSF Anthorn →
London 433 km · DCF77 → London 663 km · MSF → Frankfurt 968 km.** 116 KiwiSDRs within 220 km of the
two cities.

| receiver | DCF77 77.5 kHz | MSF 60 kHz | noise floor |
|---|---|---|---|
| Kelvedon Hatch, 32 km from London | −70.1 dBm | **−65.2 dBm** | −106.7 |
| db0whm, ~60 km from Frankfurt | −61.2 dBm | −89.7 dBm | −99.2 |
| myfritz, ~73 km from Frankfurt | **−39.4 dBm** | −76.9 dBm | −97.7 |

**DCF77 reaches 58 dB over noise near Frankfurt; MSF 41 dB over noise near London. And both metros
hear both stations** — London gets DCF77 at 37 dB, Frankfurt gets MSF at 21 dB. **That is redundancy
and a cross-check in both metros, which Chicago does not have** (WWVB only, at 1300 km).

### ⚠ WWVB was NOT detected from Chicago, and one of the two confounds is design-relevant

1. **Antenna.** The Chicago receiver reads a flat −125 dBm across the whole LF band — it is a
   *dipole*, while the European receivers that succeeded use Wellbrook ALA1530LN / active loops.
   **A null on an HF-optimised antenna is meaningless at 60 kHz.**
2. **Modulation, and this is the one that matters for design. WWVB adds BPSK phase modulation, which
   SUPPRESSES the CW carrier**, so a narrow filter at 60.000 kHz sees little. **MSF** uses
   carrier-off keying and **DCF77** reduces amplitude only to ~15%, so both retain a strong CW
   component — exactly why they measured strongly and WWVB did not. **WWVB is therefore harder to
   use for carrier phase than MSF or DCF77; it needs the known BPSK sequence stripped first.**

⚠ **Caveats on all of the above.** These are ham stations with good antennas in relatively quiet
siting — an **upper bound** on what a datacentre loopstick would see. The two Frankfurt receivers
differ by **22 dB on the same signal**, so treat these as "strongly present", not as calibrated
field strength. **What is robust is signal-minus-local-floor.**

## 3 · ⭐ eLoran is on the air and receivable in London — and a prior claim was wrong

**I had researched eLoran's US status ("no eLoran deployed in the United States") and let that stand
for Europe. Bob said there should be one station receivable in London. There is.**

Measured from Kelvedon Hatch, 40 s of IQ at 100 kHz, envelope-spectrum analysis:

| GRI | rate | dB over median |
|---|---|---|
| **6731** | 14.857 Hz | **41.0** |
| 6042 | 16.551 Hz | 14.9 |
| 7499 | 13.335 Hz | 13.7 |

Strongest lines **14.83 Hz (38.8 dB)** and **29.62 Hz (47.9 dB) = its 2nd harmonic** — a pulsed
100 kHz signal, unambiguous. The S-meter sweep shows the band shape too: peak −95.2 dBm at 100 kHz
falling to −106 dBm at 85/120 kHz, symmetric about 100 kHz.

**Confirmed by literature:** Anthorn transmits **GRI 67,310 µs, station 'Y' of chain 6731**, emission
delay 27300 µs — exactly the GRI measured. Caesium clocks replaced June 2025. **The UK announced
£155M for PNT in 2025 including £71M for a national eLoran programme** — this service is growing.
And **Anthorn transmits BOTH MSF (60 kHz) and eLoran (100 kHz), both caesium-referenced**: one site,
two complementary signals, 433 km from London.

Checked elsewhere the same day, **both negative**: Frankfurt (myfritz, 968 km) **9.1 dB — no
eLoran, too far at 100 kHz**; Chicago (Great Lakes / Champaign) **4.2 / 4.5 dB — no Loran,
consistent with the 2010 US shutdown.**

### ⚠ METHOD ARTEFACT — the 23.4375 Hz line is the receiver, not a signal

The strongest envelope line at both Frankfurt (**23.346 Hz, 29.9 dB**) and Chicago (**23.346 /
23.438 Hz, 33.4 / 10.2 dB**) is **the KiwiSDR SND audio frame rate, 12000/512 = 23.4375 Hz.** Any
future envelope analysis must exclude it.

**It strengthens the London result rather than weakening it:** London's lines are 14.832 Hz and
29.617 Hz = 2 × 14.808 — the GRI 6731 fundamental and its true harmonic, nowhere near the frame rate.

### Why eLoran matters more than AM for this project

**It is a self-resolving ladder inside one signal.** The pulse envelope gives unambiguous timing at
the microsecond level; the 100 kHz carrier inside the pulse gives fine phase with only a **10 µs
cycle (5 µs half-cycle)**. So:

- **It survives any flight trivially** — an OCXO is out by 7.5 ns at 60 minutes, six orders inside
  5 µs.
- **It needs no flight at all**: unambiguous absolute time comes from the signal itself, so the
  indoor-bootstrap and lost-integer problems get far easier than the AM story.
- It is **caesium-referenced and high power**, so unlike free-running TV towers it is *accurate*,
  not merely stable.
- ⚠ **It still does not close the last rung.** eLoran timing is ~10–50 ns differential and ~100 ns
  absolute, against the **3.08 ns** needed for a VHF carrier integer. The gap narrows from ~20×
  (AM) to ~3–15×, but does not vanish. **At the 10 ns gen-1 target, though, differential eLoran is
  close enough that in London it might deliver near-spec on its own** — making broadcast TV a
  refinement rather than the primary.

## 4 · DVB-T continual pilots are the 8VSB pilot's analogue, and there are 45–177 of them

The 8VSB pilot is a residual carrier — one CW tone 309,440.559 Hz above the lower band edge. **DVB-T
is COFDM with no residual carrier, but carries continual pilots at FIXED sub-carrier positions,
constant value across OFDM symbols, at boosted power: 45 in 2K mode, 177 in 8K** (spacing 4464 /
1116 Hz). **45–177 of them instead of one implies ~11 dB of coherent-combining gain.**

⚠ **Literature exists — do not treat this as novel:** *"Carrier Phase Tracking of OFDM-Based DVB-T
Signals for Precision Ranging"* (finds carrier-phase tracking **more** accurate than correlating
pilots for TOA); DVB-T SFN positioning papers; US patents **7126536** and **7372405** on DVB-T
position location; and **ITU-R Report BT.2253**, "GPS timing receivers for DVB-T SFN application:
10 MHz phase recovery".

### ⚠ The architectural catch: SFN transmitters are GPS-locked

| | US ATSC 1.0 | European DVB-T SFN |
|---|---|---|
| tower clocks | free-running, independent | **GPS-locked + holdover** |
| what BBG measures | the tower's own offset | ~zero by design |
| **local** GNSS outage | tower unaffected — true independence | unaffected **and accurate** — better |
| **regional** GNSS denial | towers drift as always | towers fall to holdover, **correlated with you** |

**So European BBG is *easier* for the primary use case but not GNSS-independent in the deep sense.
Be honest about this in the pitch; a European audience will spot it.**

> **This is the local-versus-systemic decomposition, reached independently and before it was named.**
> The bottom two rows are exactly that split — see
> [`gnss-failure-classes.md`](../design/gnss-failure-classes.md). For the *routine* threat a
> GPS-locked SFN is strictly better than a free-running US tower, because it is accurate as well as
> unaffected; the liability appears only in the rarer regional class. **Worth noting that this table
> got the sign right in September while the survey abstract later got it wrong** — the framing was in
> the record and not in the argument.

**SFN vs MFN is the decisive per-metro question and needs no hardware.** In an SFN several
transmitters send the same signal on the same frequency, so the receiver sees a composite and
**cannot isolate one tower's phase.** The composite is stable while nothing moves (the bias absorbs
it) but shifts if relative powers change. **MFN gives clean per-transmitter observation, exactly
like Chicago.**

> **2026-12-16 (Survey):** the US side of this question is answered from the FCC's licensing database.
> - 38 US TV stations hold single-frequency (DTS) licenses, one of them in Chicago (WTVK, RF 10).
> - Three are also ATSC 3.0 hosts.
> - Of the metros examined, Washington–Baltimore is the most European-like.
>
> [`reference/us-metros-frame-stamped-time-sources.md`](../reference/us-metros-frame-stamped-time-sources.md).

## 5 · Metro survey

| metro | primary candidate | LF | note |
|---|---|---|---|
| NYC | ATSC 8VSB — identical to Chicago | WWVB ~2500 km | easiest, no new work |
| London | DVB-T/T2 pilots, Crystal Palace + Croydon | MSF 60 kHz, Anthorn ~400 km | main sites on separate muxes → likely **MFN** |
| **Frankfurt** | DVB-T2 pilots, DAB+ | **DCF77 ~25 km GROUNDWAVE** | best LF of any financial centre |
| Tokyo | ISDB-T continual/scattered pilots | JJY 40 kHz ~250 km | Skytree dominance = **singular geometry** |
| Singapore | DVB-T2 | **none** | no local LF station |

**Frankfurt is the standout:** ~25 km groundwave to the caesium-referenced 77.5 kHz DCF77
transmitter at Mainflingen. **No skywave, so the diurnal problem that makes WWVB coarse in Chicago
largely does not apply.**

**Tokyo is the mirror of the Chicago finding** — a dominant single site gives singular geometry,
exactly as Chicago's two downtown towers do~~, and Chicago's HDOP 0.70 came from scattered LPTV~~. *(Corrected
2026-12-26, Survey: that 0.70 was computed at licence cities. At FCC transmitter sites Chicago's TV is near-singular
too, so the mirror is closer than this page said, and Chicago's spread is in its suburban FM main sites; the `2026-08-31` page §5.)*

And **DAB is Band III (174–240 MHz)**, so it penetrates buildings better than UHF — directly
relevant to the indoor case and to the outdoor→indoor transfer role.
