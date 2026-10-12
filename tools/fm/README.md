# FM 19 kHz stereo-pilot tools — versioned 2026-10-03 from MadHat `/home/bob/bbg/` (host-only since 2026-08-29)

`pilot_phase.py` (two-station live pilot phase tracking, the source of the 08-29 FM figures), `pilot_log.py`
(streaming logger) and `window_survey.py` (picks a tune window and a non-clipping gain) were host-only on MadHat —
"one version and no history, invisible to codedrift" (CLAUDE.md). Copied byte-for-byte; **they capture live from a
dongle** (`rtl_sdr` via `capture_to_file`) and are not safe to run on a bench someone else holds. The file-driven
port is `../fmpilot_raw.py`, which applies `pilot_phase.py`'s exact analysis chain to nightscan raws.
