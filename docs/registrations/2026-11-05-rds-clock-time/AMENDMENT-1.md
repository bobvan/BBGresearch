# AMENDMENT-1 to REGISTRATION.md (7fa27fba), pre-read: no window decoded yet. Operating point only.
Seen in the capture log (headroom, recorded from the data's first ~2 s): the 91.0 MHz window had 54.9 % of samples at
code 0 or 255 at 19.7 dB (all other windows so far: 0). That is converter overload, which would corrupt every station
in that window.
Rule: any window whose clip fraction > 1e-3 is RE-CAPTURED (same 185 s, same everything else) at the highest R820T gain
step in {14.4, 8.7, 3.7, 0.0} dB whose first-2 s clip fraction is ≤ 1e-4. Only the re-capture is decoded for that window,
and the overloaded original is kept and reported with its clip fraction, not decoded. If no step reaches ≤ 1e-4, the
lowest step is used and the window is flagged OVERLOADED in the result.
