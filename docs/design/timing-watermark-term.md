# "Timing watermark" — the name for the injected reference (decided by Bob, 2026-09-24)

**The thing being named:** everything we add to the received signal on its way from the
antenna to the SDR so that the signal's arrival can later be timestamped — the comb, the
PPS, and whatever filtering, dynamic attenuation or other shaping the injector applies.
Until now written variously as "the injected reference", "comb+PPS", "the injector chain".

**Decision: call it the timing watermark.** *"We inject a timing watermark into the
antenna-to-SDR path and recover it to timestamp when a signal arrived."*

**Why "watermark" and not "fingerprint"** (the candidate first proposed): a fingerprint is
*intrinsic* to the thing that carries it — and "RF fingerprinting" already means, in the
security literature, identifying a *transmitter* by its own impairments (RF-DNA). Ours is
*added*. A deliberately embedded, in-band, recoverable signal that rides with the content
and later establishes its provenance or timing is precisely what the signal-processing
literature calls a watermark. The term carries the right connotations — deliberate,
embedded, survives the channel, recoverable — and collides with nothing.

**Usage:** "the watermark" for the composite; "comb" and "PPS" remain the names of its
components where the component is what is meant. "Injector" remains the name of the
hardware that applies it. The characterisation programme's two-instrument provenance
record (`sdr-characterisation-programme.md`) is then: *the receiver* and *the watermark
chain*.

**Not yet done:** retrofitting the term through existing `docs/` and the PTTI abstract.
The abstract gets it first, in the paragraph being drafted after the 2026-09-24 validation
run; older documents keep their wording and this file is the pointer.
