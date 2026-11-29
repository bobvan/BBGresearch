# Amendment 1 to PREREGISTERED_friday_20261120.md (4ba1e183...), Caleb, 2026-11-20, before any Friday capture exists
BASIS: Thursday's and tonight's scored data only (161 used captures in five series).  In 160 of them the line at the
sidebands' midpoint stood 28.2 to 60 dB over the sidebands' floor.  In one (5 MHz, 07:04:09Z) it stood 12.0 dB over, with
sidebands 9 dB over, and its "carrier" read -1.41 Hz where its 34 neighbours lay between -0.08 and +0.27 Hz: two noise
peaks 1,000.09 Hz apart inside the search, admitted by a rule that tested the sidebands and not the carrier.

1. A NEW CONDITION FOR A USED CAPTURE: the strongest line within 0.15 Hz of the sidebands' midpoint must be at least
   **20 dB over the sidebands' floor**.  Why 20: WWV's tones are 50 % modulation, so each sideband is at most 12 dB under
   its carrier; a sideband that passes at 8 dB over the floor therefore implies a carrier at least 20 dB over it.  The
   figure also lies between the false capture (12.0 dB) and the lowest true one (28.2 dB).  A capture failing it is listed
   as "no carrier at the midpoint" and not used.
   Scorer: series_wwv_carrier_rx2.py (the registered rx scorer with this condition and item 2).  CHECKED on data already
   scored: Thursday morning 32 of 45, +0.1604 Hz, sd 0.1058; Thursday midday 28 of 42, +0.0027 Hz, sd 0.0439 -- both
   UNCHANGED; tonight's N2 becomes 34 of 45 with 07:04:09Z refused.
2. STATISTICS FIXED IN ADVANCE for every series: the mean with its standard deviation AND the median with its MAD-sd
   (1.4826 x the median absolute deviation); standard errors sd / sqrt(n/3) and 1.2533 x MAD-sd / sqrt(n/3).
3. THE PREDICTIONS ARE SCORED ON THE MEDIAN, thresholds as registered: P-morning median >= +0.050 Hz; P-midday
   abs(median) <= 0.050 Hz; P-afternoon median <= -0.020 Hz.  P-pair: the MEDIAN of (dongle - RSPduo) over the common
   minutes within 2 x 1.2533 x MAD-sd / sqrt(n) of zero (pair_two_receivers.py prints the differences; the median and
   MAD-sd are computed from its list and reported with the mean and sd).  The means are reported beside them.
4. Unchanged: receivers, launch times, the 9 s length, what is listed as not used, and that nothing is dropped for its
   value.  The night series N3 and N4 at 5 MHz stay under THEIR registration and scorer; this amendment is Friday's only.
