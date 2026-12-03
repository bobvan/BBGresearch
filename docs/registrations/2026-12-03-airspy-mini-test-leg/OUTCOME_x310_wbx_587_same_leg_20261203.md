# Outcome, scored against PREDICTION_x310_wbx_587_same_leg_20261203.md (a50db6a2...), Caleb 2026-12-03 ~04:00Z

Bob: "Moved to WBX TX/RX, direct, DB8e still on RX2 at 9:57" (03:57Z). The test leg's split port goes DIRECT to the WBX
TX/RX; the BasicRX is off the leg; the PPS copy that was on TX/RX is off the X310 (where it hangs: not said). The Mini on
the leg's other port at 5/5/5. Tool: x310_587_look.py (00d43631...) with main's x310cap.py (8bb0cddb...; RX only: no TX
call in either file, read before the run). Captures 03:57:30-03:57:51Z, 4 MS/s, 2 s, external/external, ref_locked true,
clean by the receiver's timestamps (0 lost), a fresh device per gain.
PORT CHECK FROM THE RF: at the same gain (16.5 dB) RX2 (the DB8e) read 24.6 dB more in-band power than TX/RX (-76.8 vs
-101.4 dB): the capture came from the test leg, not the DB8e.
GAIN STEP: 16.5 -> 26.5 dB. DEVIATION, stated: the "strongest carrier in band" is not a stable carrier at this tune (587
MHz is inside ch33, 584-590 MHz; the strongest bin moved from +0.686 to +0.802 MHz between captures), so the registered
check cannot be applied as written. The in-band mean power rose 10.3 dB and the strongest bin 10.2 dB: linear by those.
DETECTION (combverify --rate 4e6, rule as registered): NOT SEEN at either gain: best 16 kHz +1.7 dB margin; best 32 kHz
+1.9 dB margin. Scores at 26.5 dB: 8 +2.6, 12.5 +1.1, 16 +3.3, 25 +1.2, 32 +3.3, 50 +1.3, 64 +2.3, 100 +1.5.
READING AS REGISTERED: "X310 NOT seen: the leg carries too little comb at 587 MHz for either receiver; the Mini is not
implicated."
A CAVEAT I DID NOT REGISTER, and it may matter more than the leg's level: 587 MHz is INSIDE an occupied television
channel. The comb's lines there compete with ch33's 8VSB signal, broadband and noise-like, which combverify's notch of
eight single carriers does not remove. So "not seen" here may be "not seen by this detector inside an occupied channel"
for both receivers, and BBG2's ch33 watermark proof uses a different method and a longer capture. The comparison needs
an EMPTY UHF tune.
