# Amendment 1 (Survey, 2026-12-21 ~03:57Z, BEFORE the first capture of the window; no pilot data of any kind seen yet)

1. **The station threshold for tonight's data was impossible.** "At least 100 checkword-valid RDS groups in each of at least
   3 captures" cannot be met by a 5 s X segment, which holds at most about 54 groups (11.4 groups a second over the ~4.7 s
   decoded after the settle). For **tonight's data** a station at a site needs **at least 30 groups in each of at least 3 X
   segments**. The track's threshold (100 groups per 130 s capture) is unchanged.
2. **Which predictions need wms.** P1, P2 and P3 are intra-segment (sample-count time) and use every segment whether or not
   its capture's wms record PASSES. Their block centres then fall every 0.5 s from 0.5 s after the settle. P4 and P5 use only
   blocks centred at whole and half PHC seconds in captures whose wms records PASS at BOTH sites.
3. **The window ends at the last capture pulled before 11:30Z.**
