# Amendment 1 to PREREGISTERED_x310_wm_vs_hw_20261122.md, Caleb, 2026-11-22, before any capture of this session
REASON (Bob, today): at VHF and UHF the PPS edge is not resolvable, and in the field coarse time is taken by retuning
to HF (30.048 MHz) at intervals and carried to the VHF or UHF tune.  He asks that the limits of that be tested if they can be.
WHAT CAN BE TESTED TODAY, on the X310, whose hardware timestamps are the truth at every tune: whether the comb's FINE
time at a VHF or UHF tune stays tied to the FULL watermark timestamp taken at 30.048 MHz on the same front end.
R5 IS CHANGED TO: WBX, tunes 30.048, 50, 150 and 500 MHz, ten captures each, the list visited three times.
  At 30.048 MHz the full timestamp is recovered as on the BasicRX (PPS edge and comb edge): D_corr(30).
  At 50, 150 and 500 MHz the comb edge is chosen by the hardware timestamp, giving F_corr(tune), fine time modulo 15.625 us.
  THE TIE is T(tune) = F_corr(tune) - D_corr(30) of the same visit, wrapped to one cell.  Reported per tune: its mean
  (a constant of the front end and the comb at that tune, not predicted), its spread across the three visits, and its
  within-ten sd.  Also reported: whether the PPS edge is in fact found at 50, 150 and 500 MHz on this 12.5 MHz-wide
  receiver (it is "unresolvable" on 2 MHz receivers; not assumed here), and whether the comb can be fitted at each tune.
STILL EXPLORATORY, nothing scored: the analysis is written and hashed before the WBX data is read.
WHAT THIS DOES NOT TEST, and is said so in the paper: the field technique on a receiver with NO timestamps carries the
tie by COUNTING SAMPLES through the retune, and its limit is that receiver's clock drifting by half a cell (7.8 us)
between HF epochs.  The X310 does not drift and is not counted through a retune here, so today tests the comb's side of
the tie only.  The counting side needs a free-running receiver beside the X310 on one divider, retuning mid-stream;
not attempted today.
