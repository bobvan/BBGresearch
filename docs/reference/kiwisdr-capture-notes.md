# Capturing IQ from a KiwiSDR — the traps

Written after a survey was retracted because of the first item. These are the things that
cost real measurements, not the things the documentation already tells you.

## The IQ frame header is 20 bytes, not 10

An audio frame arrives as `SND` + flags + sequence + S-meter, which is 10 bytes — and that
is the offset most example code uses. **In IQ mode the receiver prepends a further GPS
timestamp block, making the payload start at byte 20.**

The check that settles it takes one capture: a frame is **2068 bytes**, and 2068 − 20 = 2048
= exactly **512 IQ pairs** of big-endian `int16`. No other offset divides evenly.

```
offset  8: 2060 bytes = 515 pairs
offset 10: 2056 bytes = 514 pairs      <-- wrong, and it looks plausible
offset 20: 2048 bytes = 512 pairs      <-- correct
```

Getting this wrong is quiet and dangerous rather than obviously broken:

- **It injects header words into the sample stream once per frame.** Sequence counters and
  GPS nanosecond fields are large integers, so they appear as a large excursion once every
  512 samples. That reads convincingly as **impulsive atmospheric noise** — it produced a
  kurtosis of 684 against 3.0 for Gaussian, and a whole false conclusion about sferics.
- **It swaps I and Q** (the error is an odd number of samples), which mirrors the spectrum
  about DC. Carriers still appear, at the wrong side of the tuned frequency — so a survey
  looks like it is working while assigning signals to reflected frequencies.

**The tell, if it has already happened:** histogram the gaps between the largest excursions.
If most of them are exactly `512 / audio_rate` apart — 42.67 ms at 12 kHz — the impulses are
frame headers, not weather. No atmospheric process is periodic at the packet rate.

## Verify the delivered duration, always

The stream stops after roughly **60 s** without a keepalive. Send `SET keepalive` every 5 s.
Without it a 240 s request returns 60 s of audio and reports no error at all, so **compare
delivered samples against requested duration on every capture**.

## Respect `ext_api`

The receiver's `/status` reports `ext_api`. **`ext_api=0` means the operator has disabled
programmatic access** — connections are accepted and then dropped after a few seconds. It is
a policy setting, not a fault, and the right response is to use a different receiver rather
than to retry. Check it before planning a campaign around a particular site.

## Proxy-hosted receivers need the port, not the redirect

A `*.proxy.kiwisdr.com` address redirects to port 8073 with an `http://` scheme in the
`Location` header, which WebSocket clients cannot follow. **Connect to
`<name>.proxy.kiwisdr.com:8073` directly** with a `ws://` URI.

## A free slot is not a given

Popular receivers sit at their user limit around the clock, not just at local peak hours. An
unattended campaign needs to poll for a slot over hours, not retry five times over
twenty-five minutes — that is how one scheduled run here returned nothing at all.

## Two things that must be in the plan before any detection claim

1. **A positive control in the same capture** — a transmitter known to be on air. Without
   one, a null cannot distinguish "no signal" from "no sensitivity", and that ambiguity
   cannot be repaired afterwards.
2. **A detector validated end-to-end against an injected signal of known amplitude.** Two
   estimators were tried here and neither survived that test: a median-across-periods fold
   failed at 0 dB pulse-to-noise, and a mean-across-periods fold returned a *larger*
   statistic at −40 dB than at 0 dB, being dominated by periodic structure in the stream.
   Sensitivity assumed is sensitivity not measured.
