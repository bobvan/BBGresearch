# Amendment 2 (Survey, 2026-11-25T23:30Z; no track output read yet)
From the redsea comparison on the two EPOCHS' captures: 101.1 and 101.9 now send each clock-time group twice, about
10.3 s apart, and our decoder (no error correction) catches either copy on a weak signal. Rule added before the track
is read: within a station, a reading whose e exceeds the station's lowest cluster of e by 9 to 12 s is a SECOND COPY;
second copies are analysed as their own series and never mixed with first copies in a fit or a step count. A station's
class (constant / drifts / steps) is taken from its first copies. The number of readings of each kind is reported.
