# ATSC 3.0 bootstrap: arrival-time resolution within one capture (registered 2026-11-11 before computing it)
Bob, 2026-11-11: put ATSC 3.0 into the chain figure and sections. A link needs a measured resolution and cell.
Data: H_tv207.u8 and V_tv207.u8 (BBG1, 2.4 MS/s, RF12 centre, 30 s each, ~118 bootstraps each), reference as confirmed
(fib, 0x019D, root 137; bootstrap_corr.py d3dfa9c2 generator; |k| <= 330 subcarriers, i.e. ~2 MHz of the 4.5 MHz).
## Statistic
- For each peak >= 100 x median: arrival = peak lag refined by a parabola through |corr|^2 at lags -1, 0, +1.
- Fit arrival = a + b * frame_index (least squares) per capture; resolution = sd of the residuals in ns, and the MAD x
  1.4826 beside it. Also the per-capture fitted period b.
- Within one 30 s capture the dongle's clock error is a scale term absorbed by b, so the residual is the one-shot timing
  scatter of the bootstrap at this SNR and bandwidth (receiver + path + transmitter jitter), as for PN511's 95-176 ns.
- Cell = the frame period, 246.445 ms (half-cell 123.2 ms), valid while the station keeps a fixed frame length.
## Reported, no prediction
Per capture: n, sd, MAD-sd, b. The figure uses the range over the two captures, labelled "~2 MHz of the bootstrap".
