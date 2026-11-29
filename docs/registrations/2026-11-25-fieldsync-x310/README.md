# Field sync on the X310 with hardware timestamps, 2026-11-25/26: registration, amendments, reducer and scorers

Copied byte for byte on 2026-11-29 from the author's working notes (Survey). **These files are a record and are not to
be edited:** their sha256 values are in `SHA256` and are cited elsewhere, among them by the calibration paper's tie
test, whose X310 series is reduced by `fs_reduce.py` (sha256 `1185c3b0ab44ec11…`).

| file | what it is |
|---|---|
| `REGISTRATION.md` | the plan and decision words, written before any capture |
| `AMENDMENT-1.md` | band-limited interpolation of the correlation peak; the secondary comparison handed to the tie test |
| `AMENDMENT-2.md` | capture details, the segment rule after a missed or extra pulse, antenna, start hour |
| `AMENDMENT-3.md` | a scorer fault found on the first scoring (the integer second was dropped before folding), filed after seeing nonsense output and before any correct result |
| `fs_reduce.py` | one value per capture from the detected field syncs |
| `fs_score.py` | the first scorer, kept because its fault is disclosed in amendment 3; do not use |
| `fs_score_v2.py` | the scorer the result rests on |

Result: `docs/measurements/2026-11-26-x310-field-sync-single-station-tdev.md` (it reaches `main` with the survey's other
measurement pages, before the public tag).

**To run them:** the three scripts insert the author's own working path for `tools/`; they need `tools/pn511_core.py`
and `tools/soopphase.py` from this repository on the Python path. The line is left as written so the hashes hold.
The raw captures (about 4,800 files) are not in the repository; they are available from the author.
