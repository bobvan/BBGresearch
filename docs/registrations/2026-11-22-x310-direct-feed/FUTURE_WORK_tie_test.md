FUTURE WORK (Caleb, 2026-11-22; Bob's question, the lead's advice): the HF-retune tie on a receiver WITHOUT timestamps has
never been checked against hardware timestamps.  Design: a TV antenna and the watermark on one divider feeding the X310's
WBX and a dongle; the dongle runs as in the field (a stream at UHF with HF epochs at 30.048 MHz, carrying its cell by
counting samples); both time the SAME television field sync, the dongle through its tie and the X310 by hardware; a slipped
cell shows as a 15.6 us jump between them.  Needs: a field-sync timer on the X310 (does not exist), a registration, and a
night of data.  It brings back a shared-split network, so the direct-feed result of 11-22 does not carry over to it.
What 11-22 DID show, on the X310 only: fine time holds at 50, 150 and 500 MHz from the sidebands; the PPS edge fails as
a coarse mark by 50 MHz (3 wrong cells in 30).  NOT obtained on 11-22: a full timestamp at 30.048 MHz on the WBX.
