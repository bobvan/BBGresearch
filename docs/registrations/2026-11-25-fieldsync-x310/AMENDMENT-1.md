# Amendment 1 (Survey, 2026-11-25T12:41Z, before any capture exists)
The registration says each field's arrival is found "by parabolic interpolation of the correlation magnitude". At
6.25 MS/s a sample is 160 ns and a bare parabola has a bias of several ns that depends on where the peak falls between
samples, which changes from capture to capture. The reducer therefore interpolates the complex correlation 16 times by
band-limited (FFT) interpolation about the peak and then fits the parabola. Tested in fs_reduce.py --selftest against
synthetic field syncs at known fractional delays (error under 3 ns required). Nothing else changes.

## Added 2026-11-25T12:41Z, still before any capture: the secondary comparison is Caleb's, not mine
Caleb registered the tie test as his own (~/bbg-archive/calibration-paper-sources/tie-test-20261125/, sha256 d6134ea2...,
12:41Z). My registration's secondary said the comparison would be taken "modulo the 15.625 us comb cell". That is WRONG
for the purpose: a slipped cell is a multiple of the cell, so that reduction hides it. I withdraw my secondary; his rule
governs (both series modulo the FIELD period, differenced as they stand). I hand him, per RF 33 capture: first-sample
time, clean flag, the capture value, the fitted station rate, and per-field arrivals. I stay out of his verdict.
Scorer selftest note: the 5-sigma running-median outlier rule drops about 1 good point in 500 by chance on white noise.
