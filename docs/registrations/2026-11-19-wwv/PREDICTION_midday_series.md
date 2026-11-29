# Prediction for the midday carrier series, fixed before it is taken (Caleb, 2026-11-19, written about 15:0xZ)
Series: wwv_series_3, 45 captures of 9 s from about 18:19Z, same registration (PREREGISTERED_wwv_carrier_series.md) and
script (series_wwv_carrier.py, sha256 802b338b...), same receiver settings, P-LOOP untouched and peaked for 10 MHz.
MORNING, for reference (wwv_series_2, 14:14 to 14:58Z): mean +0.1604 Hz, sd 0.1058 Hz, 32 used.
STANDARD ERRORS: successive minutes are not independent (the carrier wanders over several minutes), so the standard error
of a mean is taken as sd / sqrt(n / 3), not sd / sqrt(n).  Morning: 0.1058 / sqrt(32 / 3) = 0.032 Hz.
Let m and s be the midday mean and its standard error by that rule, and c = sqrt(s^2 + 0.032^2).

READINGS, fixed now:
 "DOPPLER" (the morning's +0.16 Hz was the path, not the scale):  m < +0.080 Hz  AND  (0.1604 - m) > 2 c.
 "STAYS"   (the offset is there at midday too; the scale, or something common to both epochs, is in question):
           abs(m - 0.1604) <= 2 c.
 "UNCLEAR": anything else, including m below -0.080 Hz, or fewer than 15 captures used.
WHAT NEITHER READING SHOWS: a midday mean near zero does not prove the comb's scale right to better than the midday
Doppler's own mean, which is small but not known to be zero; and "STAYS" would not by itself say whether the comb, the
receiver or the path is responsible.  Nothing here is a claim about September.
