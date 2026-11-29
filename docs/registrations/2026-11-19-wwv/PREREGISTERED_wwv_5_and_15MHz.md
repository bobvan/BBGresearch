# Pre-registered: the WWV identity rule and carrier series at 5 MHz and 15 MHz (Caleb, 2026-11-19, before any such data)
The rule is PREREGISTERED_wwv_identity_v2.md and the series PREREGISTERED_wwv_carrier_series.md, word for word, with
three parameters changed and nothing else:
  carrier 5 MHz:   wmcap --tunes 5e6  (receiver tune 5.300000 MHz);  scale from comb lines 155 and 157 (4.960, 5.024 MHz)
  carrier 15 MHz:  wmcap --tunes 15e6 (receiver tune 15.300000 MHz); scale from comb lines 467 and 469 (14.944, 15.008 MHz)
  "exactly 10 MHz" reads "exactly the carrier".
Scripts: score_wwv_identity_v2p.py and series_wwv_carrier_p.py with --carrier-mhz 5 or 15.  They are the frozen scripts
with those parameters taken from the command line; the diff against the frozen ones is seven added lines and two
changed.  CHECKED on data already scored: with --carrier-mhz 10 the identity script reproduces wwv_id_1 capture 0's
frozen verdict line for line (gate, tone PASS, tick FAIL 7.6 sigma), and the series script reproduces the first capture
of wwv_series_2 (+0.2361 Hz).
NIST's tone table is the same for all WWV frequencies.  WWVH also transmits on 5 and 15 MHz (as on 10); its tones are
printed and not scored, as before.
CONDITIONS TO RECORD WITH ANY SUCH CAPTURE: the antenna and the frequency it is peaked for (the P-LOOP did not resonate
below about 5.2 MHz on 11-19 morning; Bob intends to try 5 MHz), the gain, the comb's level at those lines, and a 9 s
look for clipping first.  The identity rule is scored on 35 s captures placed as for 10 MHz (stream start near second
33); the series runs only after a tone PASS on that frequency the same day.
A FAIL or NOT TESTABLE on 5 or 15 MHz is reported as such and says nothing about 10 MHz.
