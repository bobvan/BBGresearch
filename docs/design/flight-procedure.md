# Flying a BBG clock into a datacentre

*Working note, 2026-09-02. Supersedes the 5-minute-walk assumption in the design sketch.*

## What the flight is for

A BBG clock sited indoors has no sky view, so it takes GNSS time from broadcast
signals timestamped by other metro clocks that do. The network supplies everything
except **one local constant** — the geometric delay to that rack, the indoor multipath,
and the node's own hardware delay. Nobody outside the building can know it.

**The flight exists to establish that one constant.** It does not deliver time. It
delivers **one epoch on arrival, good enough to fix the carrier integers.** After that
the carrier carries the time and oscillator drift stops mattering — the calibration
becomes permanent rather than perishable.

The clock must therefore **stay powered and running throughout**. A powered-off
oscillator has no phase relationship to before it was off, so it arrives carrying
nothing regardless of how good it is. Powering down also causes OCXO retrace.

## The flight is 30-60 minutes, not 5

Datacentre security: forms, badges, biometric ID, metal detectors, luggage scanning.
A free-running oven degrades as t^2 (7.5 ns at 1 h):

| flight | OCXO error | vs 162 MHz (3.09 ns) | vs AM 600 kHz (833 ns) |
|---|---|---|---|
| 15 min | 0.47 ns | OK | OK |
| 30 min | 1.88 ns | OK — 1.6x margin | OK |
| 45 min | 4.22 ns | **FAILS** | OK |
| 60 min | 7.50 ns | **FAILS** — 2.4x over | OK — 111x margin |

**OCXO flight limits: 38 min @162 MHz, 49 min @FM, 10.5 h @AM. Rb: 11 h @162 MHz.**

**A 60-minute flight breaks the VHF integer on a free-running OCXO.**

## Commissioning phase order (revised 2026-09-02)

**Mount first, survey and charge in parallel, fly second.** The clock is installed in
its **final deployment position** before anything else.

| phase | what happens | why here |
|---|---|---|
| **1. Mount + power** | Fit in the final rack position. Power up. | Everything after depends on measuring *this* spot. |
| **2a. Indoor survey** | Sweep the spectrum from the final position: which towers are audible, at what SNR, noise floor, fade statistics. Run long enough to catch a **diurnal cycle** if the site allows. | Multipath *variation* is the fatal term and it moves with the working day. |
| **2b. Charge** | Battery charges in parallel. | Free wall time; the flight needs it. |
| **2c. UI up** | Phone associates; web GUI reports progress on 2a/2b. OLED shows phase + next action. | Operator has something to watch and a fault code if not. |
| **3. Go for flight** | Survey identifies the towers this position can use; battery charged. | **Fails early and cheaply** — if the site can't hear anything usable you learn it before any trip. |
| **4. Car park** | GNSS discipline; observe those *specific* towers; reach the mesh over WiFi/hotspot; go/no-go. | Check is now specific: is the mesh tracking the towers **this site** can hear? |
| **5. Flight** | 30-60 min, battery, never powers down. | |
| **6. Arrival** | Fix the integer; form `bias`. | |
| **7. Steady state** | Serve PTP; demote clockClass if the integer is ever lost. | |

**Why this order is better than surveying after arrival:** it makes the car-park
go/no-go *specific* rather than generic, and the survey doubles as the site
qualification measurement we already listed as an open item — indoor noise floor and
fade statistics at that exact spot. **Commissioning generates the data that validates
the deployment.**

## Procedure

**0. Hardware.** The unit must have its **GNSS module populated even though it is
indoor-sited**. Hardware fit and siting are independent properties. Leave it fitted
afterwards so the unit can be re-flown if it ever loses the integer.

**1. Parking lot, sky view. REQUIRES INTERNET.** The clock must reach the rest of the
mesh from the car park, before committing to the trip. Three reasons:
- **Confirm the towers it will use indoors are actually being tracked by other nodes.**
  If nobody else is watching them, their offsets will not be available inside and the
  calibration fails after you have already cleared security.
- **Contribute its own sky-view observations** at the moment they matter most — this
  clock has GNSS right now and can sharpen the network's estimate of those towers.
- **Prove the whole pipeline end to end** somewhere you can still debug it. A car park
  is a much better place to discover a broken correction feed than a data hall.

Note the offsets measured here go stale during the flight — ch26 drifts ~12 ns over
1000 s and ~24 ns over 3000 s — so **fresh offsets are still needed on arrival**, over
the datacentre's own network. The car-park connection does not replace that.

**Connectivity implication:** a car park has no Ethernet, so the Pi needs **WiFi, and
must be configurable for a phone hotspot or similar**. This is comfortable because of
the property the design already relies on: the Internet path carries **slowly changing
corrections, not time** — low bitrate, latency irrelevant. A hotspot would be hopeless
for time transfer and is entirely adequate for corrections.

Practical requirements that follow:
- WiFi credentials must be settable **headlessly** — no monitor in a car park.
- Assume **captive portals, NAT and no inbound connections**: the clock must be a
  client that polls out, never a server waiting to be reached.
- Must **retry rather than fail** if the link drops mid-calibration.
- Management/correction traffic over WiFi is separate from the i226 PTP interface;
  that separation is fine and arguably desirable.

**1a. Original step —** Power up on battery. GNSS-discipline the oscillator to
UTC and let it settle. Simultaneously observe the transmitters that will be used
indoors, and pull their current offsets from the network. The oven now knows UTC to the
node's outdoor accuracy, ~10 ns.

**2. The flight.** Battery. **Do not power down; do not interrupt the oven.** GNSS lock
drops at the door — expected. Keep tracking a broadcast carrier for as much of the walk
as the building allows: **the binding constraint is the longest signal gap, not total
transit time.** If the unit hears a tower through the lobby and only loses it in the
lift and the shielded hall, the oven bridges minutes rather than an hour.

**3. Arrival — fix the integer.** Oven error must be under half a cycle at the carrier
being resolved. See the table above.

**4. Form the constant.**

    bias = observed_phase - UTC(from oven) - transmitter_offset(from network)

One number, absorbing geometric delay to the rack, indoor multipath, and node hardware.
**The node never needs to know where it is inside** — no indoor survey, no geometry.

**5. Steady state.** `UTC = observed - transmitter_offset - bias`, indefinitely. Oven
drift no longer matters. Transmitter offsets arrive continuously from sky-view nodes.

**6. Serve PTP** to the racks, against the 10 ns gen-1 target.

## Surviving a 60-minute flight — ranked

1. **Rubidium.** 11 h at 162 MHz. Fixes the VHF integer directly. Costs weight, power,
   money. **Currently the only demonstrated answer.**
2. **Track a tower through the flight.** Reduces the dark gap to minutes. Free if the
   building permits it; unknown until tried. LF/AM penetrate better than VHF.
3. **Commission on the AM rung.** 833 ns tolerance makes flight duration a non-issue —
   **but see the caveat below. This does not currently work end to end.**

## The AM caveat — important

AM survives the flight but **does not close the climb to VHF.** Our RSPduo survey
measured AM carrier phase at **18 m (~60 ns)**; fixing the 162 MHz integer needs
**3.09 ns**. That is 20x too coarse, and our notes already record the ladder gap as
"not closed".

So commissioning on AM leaves you holding a 60 ns solution, which misses the 10 ns
gen-1 target. AM becomes viable only if an intermediate rung is demonstrated.
AM is also **day-only** — phase measures 0.59 m in daylight but 3.02 m after sunset
once skywave arrives. Commission in daylight regardless.

## Failure modes

- **Post-arrival outage** longer than the holdover tolerance costs the integer:
  **OCXO 38 min, Rb 11 h** at 162 MHz. Then you need another flight, or a re-climb.
- **Multipath variation is fatal** — 3.3 ns per metre of wander. Multipath *magnitude*
  does not matter at all; it is absorbed into the bias.
- **Switching noise** is a bounded risk: impulsive noise does not average away.
- **Attenuation** is probably not a threat (~114 dB margin).

## Open measurements, in priority order

1. **Carrier phase stability at a fixed indoor point over 24-72 h.** The crux. Decides
   whether the whole scheme works. Not yet done.
2. **Fade statistics** against the holdover tolerances above.
3. **Signal availability along an actual entry route** — lobby, lift, hall. Decides
   whether option 2 above is real.
4. Sensitivity to human activity: maintenance window vs quiet night.
5. Noise floor and level per band, inside vs outside.
6. How many transmitters are simultaneously trackable indoors, and whether it depends
   on where in the building you are.

## Fail loudly — a design principle, not just a commissioning convenience

**Decision (2026-09-02): the clock refuses to start the flight unless every
precondition is met, and says so unmistakably.**

This follows from the threat model rather than from convenience. BBG's pitch is that a
mesh detects a source that *stays up and lies*. A BBG clock must therefore never be
such a source itself. Silently serving time it cannot justify is the one failure mode
the whole architecture exists to catch.

### Go / no-go before leaving the car park
1. GNSS locked, position settled, adequate satellites.
2. Oscillator disciplined **and settled** — not still warming or pulling.
3. Mesh reachable, **and the specific towers to be used indoors are tracked by other
   nodes**. This is the one that fails after you have cleared security.
4. Those towers actually audible from the car park at adequate SNR.
5. Battery charged for the flight plus margin.
6. Green must be **sustained**, not instantaneous — do not walk in on a transient.
7. Record *why* on failure. A red light nobody can diagnose is barely better than none.

### How it signals, given there is no screen in a car park
- **A physical indicator on the HAT** — unambiguous without any other device. Required,
  because the thing that failed may be the network.
- **A status page served over the hotspot.** Pleasingly, the phone providing
  connectivity is also the display. Works whenever the network does.

### After deployment, the same principle applies through PTP
If the integer is lost or unverifiable indoors, the clock must **not** keep serving as
though nothing happened. The standards-compliant way to fail loudly is to demote
`clockClass` and clear `timeTraceable`, so downstream consumers see the degradation
rather than inheriting a confident wrong answer. A BBG clock that quietly serves bad
time is precisely the adversary its own threat model warns about.

## VLF receiver notes

### WWVB needs its BPSK stripped; MSF and DCF77 do not

Measured 2026-09-03 via KiwiSDR: MSF read 41 dB over the local noise floor near London
and DCF77 58 dB near Frankfurt, both with a plain narrow filter on the carrier. **WWVB
did not appear at all** from Chicago-area receivers. Two confounds, and the second is a
design requirement:

1. **Antenna.** The Chicago receivers are HF-optimised — one is a bare *dipole* and
   reads a flat -125 dBm across the whole LF band. A null there is meaningless.
2. **Modulation.** **WWVB carries BPSK phase modulation, which suppresses its CW
   carrier.** A narrow filter at 60.000 kHz therefore sees very little. **MSF** keys the
   carrier fully off, and **DCF77** only drops amplitude to ~15%, so both retain a strong
   CW component — which is exactly why they measured strongly.

**So a US BBG clock must strip WWVB's BPSK before tracking carrier phase.** The sequence
is public and deterministic, so this is tractable: recover the second boundary, generate
the expected phase sequence, and de-rotate before integrating. Options in increasing
order of gain: square the signal (removes the +/- sign at the cost of doubling phase
noise); or decode the frame and de-rotate coherently (full gain, needs frame lock).
**European clocks need none of this** — MSF and DCF77 can be tracked with a plain
narrowband carrier loop.

Consequence for the project: **Chicago has the weakest VLF position of the three metros**
(WWVB only, 1300 km, BPSK to strip, no eLoran), yet it is the prototype site. Anything
proven about the VLF rung here will understate London and Frankfurt.

### No VLF comb, and no resonating

The comb is **never injected into the VLF path** — it enters the RF lines through the tap
resistors, while the loopstick is a separate antenna on a separate input, and the 100 pF
high-pass already strips the comb fundamental by 56 dB. Comb lines (50/150/250 kHz) also
miss every station.

**The VLF chain is synchronous by construction**: the SAR ADC's convert edge comes from
the node reference, so sample instants are known. No tuner PLL, no USB resampling, nothing
for a comb to calibrate. What a comb *would* have calibrated is analog group delay — so
keep Q low. A Q=200 resonant loopstick has **1.06 ms** of group delay and turns a 100 ppm
component drift into **~106 ns** of timing error, against **0.5 ns** untuned. Stay untuned.
