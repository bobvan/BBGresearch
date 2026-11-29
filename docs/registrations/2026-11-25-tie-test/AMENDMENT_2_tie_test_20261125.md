# Amendment 2 to the tie-test registration (Caleb, 2026-11-25, before any capture of the run)

Cause: the lead's reading of the code (not run) on how the UNGATED re-reduction can be made. It narrows what "ungated"
means; nothing else changes.

- UNGATED = pn511c's offline replay of the archived segment (--seg <segment> --from-start --once --out <new file>) with
  ttcore's switch NOGATE set, and no other parameter changed. NOGATE disables ONLY the tie-quality gate (four chunks
  agreeing to 5 ns, residual under 0.05 rad). A tie that fails that gate is then kept and does not end the chain block.
- STILL ON in both scorings, and not mine to turn off: a reported sample drop between ties, a split-segment closure, end
  priors differing beyond the dq threshold (pair not reported), a segment too short or with too few fields. Rows withheld
  for those reasons are absent from BOTH scorings. The lead gives the count of each from the replay's log, and the
  result is stated with those counts: the test says nothing about ties withheld for those reasons.
- If the replay with NOGATE fails for a reason that cannot be fixed without changing a parameter, the ungated scoring is
  "not done".
- A chain block never crosses a contobs segment boundary (a 24 h roll; MadHat's at about 00:57Z). The night may span two
  segments; N is summed over blocks as already registered.
- The X310's time set once and intact is the lead's to judge before the start and to watch (a PPS latch read before
  every capture, recorded); a capture whose latch or first-sample time is wrong is not used.
