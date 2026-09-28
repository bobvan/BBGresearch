# RX-888 MKII — what it is, why it matters here, and what it needs before it can be measured

**2026-09-27.** Bob attached one to **MadHat** and put terminators on both the HF and VHF inputs so
characterisation can start terminator-first. It is **electrically present and functionally mute** —
see §Status. Specifications below are the **vendor's** (Bob's paste from the AliExpress listing),
marked as such; nothing here is measured yet.

⚠ **The listing could not be cached in doclib.** `doclib add` and a plain `curl -L` both die in a
302 redirect loop (AliExpress refuses non-browser fetches), so **this page is the record** rather
than a pointer to one. That makes the spec transcription below load-bearing, and it is exactly the
case for transcribing rather than linking: a marketplace listing is both uncacheable and ephemeral.
*(Incidental doclib bug: `doclib search "RX888"` errors with `Bad FTS query … no such column: 888` —
the FTS tokenizer splits on the digit boundary. Search `LTC2208` or `MKII` instead.)*

## Why this receiver matters to this project, in one line

**It is the first receiver in the lab other than the X310 that accepts an EXTERNAL REFERENCE CLOCK.**
`receivers-without-reference-ports` currently records that only the X310 can take the lab's
reference. If the RX888 MKII's external-clock input works, the receiver's own clock error stops
being an unknown we have to estimate from the comb slope — we can *remove* it instead of measuring
it. For calibration work that is a bigger deal than any of its other specifications.

⚠ **But the reference is 27 MHz and the lab's GNSSDO puts out 10 MHz.** The vendor says "External
27Mhz reference clock support" and "Jumpers can select internal reference clock or external 27Mhz
reference clock" — a specific frequency, not a range. So this needs either a 27 MHz source locked to
the house reference, or a 10 → 27 MHz synthesiser. **Check before planning around it**; a reference
input we cannot drive is not a reference input.

Second-order interest: a **16-bit** converter. Every dongle result this project has is 8-bit, and
today alone two measurements were wrecked by 8-bit saturation (both dongles rail below 2 MHz on a
bare whip). 16 bits is ~48 dB more theoretical range, which is the difference between "levels are
upper bounds" and "levels are levels".

## Status — attached, and cannot yet be talked to

| | observed 2026-09-27 |
|---|---|
| host / bus | **MadHat**, `3-1`, arrived 20:22:05 |
| USB ID | `04b4:00f3` — Cypress **FX3 in DFU mode**, `iProduct` "WestBridge" |
| kernel driver bound | **none** |
| host software | **none** — no `libsddc`, no `sddc_test`, no `ExtIO_sddc`, no `rx888_stream`; SoapySDR modules are `libsdrPlaySupport.so` only |
| firmware image on disk | **none found** |
| negotiated speed | **480 Mbit/s** (USB 2 high speed) |

**DFU mode means no firmware is loaded.** An FX3 ships as a bare USB bridge; the RX888's personality
is pushed to it at every power-up. Until that happens it is not an SDR, and **no measurement of any
kind is possible** — including the terminated baseline. This is a software task, not a bench task.

### What it needs, in order

1. **A host library and the FX3 firmware image.** The vendor text names the lineage: *"During MKII
   development we worked closely with IK1XPV, the author of BBRF103, to develop his new driver. The
   new driver now supports RX888 and RX-888 MKII."* That is the `ExtIO_sddc` / `libsddc` family.
   Both the firmware `.img` and the library must come from the same release, and **the MKII needs a
   build new enough to know about the R828D tuner and the separate HF attenuator** — an RX888-v1
   driver will either refuse it or mis-set the gain chain.
2. **Verify the speed after firmware loads.** 130 MSPS × 16 bit = **2.08 Gbit/s**, which requires USB 3
   SuperSpeed. It is currently on **Bus 003, a 2.0 root hub**; MadHat's two SuperSpeed root hubs
   (Bus 002 and Bus 004) are **empty**. ⚠ I cannot tell from `lsusb` alone whether it is in a
   USB-2-only socket or is a HS-only DFU device in a USB-3 socket — an FX3 in DFU enumerates at high
   speed either way, and a HS device in a SS port still appears on the companion 2.0 hub. **The test
   is after firmware: read `/sys/bus/usb/devices/*/speed` and require 5000.** If it stays 480, move
   the plug. At 480 Mbit the device is capped near 30 MS/s, i.e. ~15 MHz of usable span instead of 64.
3. **Then terminator-first** — noise floor and birdie sweep with both inputs terminated, which is the
   state Bob has already set up. That is the entry point for any new receiver here: trivial to rig,
   a property of the receiver alone, and the only receiver measurement exactly reproducible later,
   so it can be diffed rather than re-quoted.

## Vendor specifications, as given, with the inconsistencies marked

**Converter and ranges.** LTC2208, **16-bit, 130 MSPS**. HF path **1 kHz – 64 MHz**, up to 64 MHz
real-time bandwidth. VHF path **64 MHz – 1700 MHz** via an **R828D** tuner (replacing the
RX888 v1's R820T2 — the same family as our dongles' tuner, one generation on), up to 10 MHz
real-time bandwidth. **0.5 ppm VCXO.** Software-switchable 3.3 V bias-tee on HF/VHF. ADC **Rand** and
**Dither** under software control. Enhanced 64 MHz LPF for image suppression.

⚠ **The gain-chain numbers do not agree between the two halves of the listing** — worth knowing
before anyone treats either as a calibration input:

| quantity | "Features" section | "Specification" section |
|---|---|---|
| HF attenuator | 0 to **−31.5** dB | **−32** to 0 dB |
| VGA | **−10** to **+33** dB | **−11** to **+34** dB |
| HF total | **−41.5 to +33 dB** (= −31.5 + −10, consistent with *Features*) | not stated |
| VHF total | **0 to 55 dB** | not stated |

The *Features* pair is self-consistent (−31.5 + −10 = −41.5; +33 max). The *Specification* pair is
not the same numbers. And **the VHF "0 to 55 dB" exceeds the VGA's own 43 dB span**, so roughly
22 dB must come from the R828D's own gain — plausible but unstated. **Treat every gain figure as a
claim until stepped**, which on this bench is not a formality: a pad value in our record has
disagreed with the bench three times in four days.

## First questions worth answering, once it talks

1. **Does the external 27 MHz input actually lock**, and can we drive it from the house reference?
   This is the one that changes what the receiver is *for*.
2. **Terminated noise floor and birdies**, HF and VHF, against the dongles' terminated baselines.
3. **Does 16 bits remove the saturation problem** that caps every MF/HF level we take on a dongle?
4. **Rand/Dither on vs off** — both are ADC artefacts-suppression features, so they belong in the
   conditions of every capture, and "measured with dither on" is not the same instrument as off.

## Driver research, 2026-09-27 — Bob's link is the original, but not the best Linux path

Bob offered `github.com/ik1xpv/ExtIO_sddc` and asked for independent research. It is the ancestor of
the whole family and it **does** build on Linux (CMake, `libfftw3-dev`, and a **SoapySDR module**
added in v1.4, plus `libsddc`), with the FX3 firmware as **`SDDC_FX3.img`** at the repo root.

⚠ **But its README detects only "BBRF103, RX888" at runtime and never mentions the MKII or the
R828D.** The vendor's listing claims *"the new driver now supports RX888 and RX-888 MKII"*; the
repository does not say so. **Vendor claim, unconfirmed upstream** — exactly the asymmetry that the
NooElec "cannot do HF" entry taught us to check rather than inherit.

| option | what it is | fit for us |
|---|---|---|
| **`ringof/rx888-firmware` + `librx888`** | open FX3 firmware **written for the mk2**, plus a Linux host library, CLI tools and a GNU Radio 3.10 OOT module | **the most likely path.** Purpose-built for this exact board |
| **`ka9q-radio`** | native RX888 support, multichannel, claims the **MkII at full 129.6 MSPS** | full rate is quoted for *"a mid-range x86"* — see the Pi question below |
| **`fventuri/libsddc`** | maintained Linux-focused fork of the sddc lineage | fallback / cross-check |
| `ik1xpv/ExtIO_sddc` | the original; Windows ExtIO plus `libsddc` | works on Linux, but MKII support unstated |

### ⚠ Two findings that change what can be measured, before any driver is installed

1. **THE R828D VHF TUNER IS DETECTED BUT NOT DRIVEN BY THE OPEN FIRMWARE.** VHF needs a *host-side*
   tuner driver talking over the FX3's I2C passthrough (`I2CWFX3`/`I2CRFX3`), and that does not
   exist in a usable form. HF via the LTC2208 works and is quoted as **0–32 MHz** in that stack —
   not the vendor's 1 kHz–64 MHz. **So the VHF input Bob has terminated may be unusable regardless
   of the terminator**, and the HF span may be half the advertised figure. Both are software limits,
   not hardware ones, but they bound what a characterisation can say this week.
2. **Full rate on a Raspberry Pi is an open question.** 129.6 MSPS × 16 bit = **2.07 Gbit/s**
   sustained over USB 3 *plus* the host processing. `ka9q-radio` quotes a mid-range **x86** for that;
   MadHat is a Pi 5, and this project has already met the Pi 5's limits once (the "X310 lockups"
   that were the `macb` driver, 12.5 MS/s safe and 25 MS/s fatal). **Do not plan a 64 MHz-span
   measurement on a Pi until the rate is demonstrated.** A reduced-rate mode is the sane first step
   and is also all a terminated baseline needs.

**Order of work, revised by the above:** get `librx888` + the mk2 firmware, prove enumeration at
SuperSpeed (`speed == 5000`), take the **HF** terminated baseline at a modest rate, and treat VHF as
blocked on a tuner driver rather than on the bench.

---

## 2026-09-27 evening — the FX3 will not stay on the bus, and NEITHER of my two earlier "the firmware doesn't bring up USB" readings was tested

**Status: the upload has never actually run against the hardware.** Three attempts, three
`LIBUSB_ERROR_NO_DEVICE` at `rx888_open`. I had been reading that as *the image loads and the
new personality fails to enumerate*. It is not. It means the device was **already gone from the
bus** when the uploader tried to claim it.

### The control that settles what the message means

Run the identical command with the device **provably absent** (`lsusb -d 04b4:` empty):

```
$ lsusb -d 04b4:                      # confirmed ABSENT
$ ./rx888_stream -f firmware/SDDC_FX3.img -s 32000000 -v
rx888_stream: rx888_open: LIBUSB_ERROR_NO_DEVICE
```

**Bit-identical to what all three "real" attempts printed.** So the message carries no
information about the firmware, the image format, the USB speed, or the port — it is the
absent-device message, and I had been reading a diagnosis into it.

Ruled out at the same time: this is *not* a wrong-PID usage error. `librx888.c` tries the app
PID and falls back to the boot PID (`find_device(ctx, RX888_PID_APP, …)` at :229, then
`RX888_PID_BOOT` at :237), so a DFU-mode device is a device it knows how to open.

### What the bus log actually shows

```
20:22:05  usb 3-1: new high-speed USB device number 88   04b4:00f3  (DFU)
21:23:15  usb 3-1: USB disconnect, device number 88          lived 61 min
21:25:25  usb 3-1: new high-speed USB device number 89   04b4:00f3
21:35:28  usb 3-1: USB disconnect, device number 89          lived 10 min
21:43:22  usb usb4-port1: config error
21:56:19  usb usb4-port1: config error
21:56:23  usb 3-1: new high-speed USB device number 94   04b4:00f3
21:57:38  usb 3-1: USB disconnect, device number 94          lived 75 s
          …and nothing since: port 3-1 unbound, device absent 8 s and 5 min later
```

Two things in there that matter:

- **It leaves the bus and does not come back.** Every recovery so far has needed a physical
  replug. On the last one, `lsusb` found it present at the top of my command and the uploader
  got `NO_DEVICE` seconds later — so it dropped off in the window between a sysfs read and a
  libusb open. The clean `USB disconnect` with no accompanying `-71`/reset/babble line is what
  the host prints when the device simply stops answering.
- **`usb usb4-port1: config error`, twice, each time 4 s before a high-speed enumeration.**
  `usb4` is the SuperSpeed root hub for the *same physical port* as `usb3-1`. So on every plug
  event the SS link fails to configure and the device falls back to high speed. That is a
  reproducible host-side SuperSpeed failure on that port, and it is the first
  hardware-side symptom in this whole chase.

⚠ **This is NOT a revival of "USB 2.0 is the cause", which Bob correctly rejected.** His
rejection was about *bandwidth*, and he was right: an FX3 in DFU enumerates at high speed
regardless, so 480 Mbit/s says nothing about the port — a caveat written into this very
document and then reasoned past. The new claim is different and has its own mechanism: the
SuperSpeed link on that port **errors on every plug**, and a device whose SS link will not
configure is a candidate for the instability, independent of how much bandwidth DFU needs.

### The one test that separates the rivals

| hypothesis | predicts |
|---|---|
| **H1 electrical/link** — the FX3 or that port cannot hold the device up | a bare **descriptor read** kills it, with no upload attempted |
| **H2 upload-triggered** — the image transfer resets it and the new image never enumerates | a descriptor read is survivable; only an upload kills it |

`lsusb -v -d 04b4:` is exactly one round of control transfers and uploads nothing, so it
discriminates in one command. **On the next replug, run that FIRST** and only then the
uploader. If a bare descriptor read drops the device, no software fix exists and the next move
is a different port (ideally one whose SS link configures cleanly) or a powered hub.

### Method note

The absent-device control cost one command and invalidated three sessions' worth of
interpretation. It is the "make the guard fire on a case you construct" discipline applied to
an **error string**: I had treated `NO_DEVICE` as evidence about the firmware three times
without once checking what the same command prints when there is provably no device. An error
message is a measurement, and it needs its negative control like any other.
