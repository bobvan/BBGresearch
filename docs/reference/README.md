# Reference

Durable how-to and specification material — the things worth re-reading when the work
returns to a topic months later.

| Document | Covers |
|---|---|
| [disciplining-a-nic-phc-to-an-external-pps.md](disciplining-a-nic-phc-to-an-external-pps.md) | Locking a NIC's hardware clock to an external PPS: the both-edges-only limitation, tools that fail silently on negative arguments, and why a residual phase offset is the calibration rather than a fault |
| [tone-frequency-estimation.md](tone-frequency-estimation.md) | Matching the FFT interpolator to the window — a mismatch biases by up to 0.7 bins, and the bias vanishes at the bin centre so it hides well |
| [eloran-signal-spec.md](eloran-signal-spec.md) | The UrsaNav ILA-40 eLoran signal specification tutorial — citation and why it matters (PDF in the shared doc cache, not the repo) |
| [kiwisdr-capture-notes.md](kiwisdr-capture-notes.md) | Capturing IQ from a KiwiSDR: the 20-byte IQ header, keepalive, `ext_api`, and why a null needs a positive control |
| [lf-loopstick-guide.md](lf-loopstick-guide.md) | Buying or winding a 60–100 kHz ferrite rod antenna |
| [1990-tv-carrier-frequency-transfer.md](1990-tv-carrier-frequency-transfer.md) | Prior art: broadcast carriers for frequency transfer, and why its enabling condition is gone |
| [prior-art-lineage.md](prior-art-lineage.md) | The established literature on broadcast common-view time transfer, and what remains distinctive here |
| [memory-recall-and-the-unindexed-files.md](memory-recall-and-the-unindexed-files.md) | How agent recall actually resolves: it is index-mediated, a memory is indexed at THREE layers (`MEMORY.md` hook → file `description:` → body), the loaded index is a stale snapshot during any un-indexing, and the byte cap and the per-hook length guideline are different limits |
