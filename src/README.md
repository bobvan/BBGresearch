# src/ — production code

What a BBG clock runs (Bob, 2026-10-05): `bbg/bbgld.py` (the daemon: PHC, KF, executive, radios, UI),
`bbg/bbgld_radio.py` (its per-radio worker), `bbg/bbgldctl.py` (control client), `bbg/bbgkf.py` (the filter),
`bbg/phcguard.py` (host-declared PHC off-limits). Arm daemons (`bbgad@<arm>`) land here as they are written.

**Contract:** `tools/` may import from `src/`; `src/` never imports from `tools/` — except the transitional list at the
top of `bbg/bbgld.py` (tm2servo, rtldirect, radiolock, nightscan, `tools/radios.json`), each to be promoted with a
selftest, coordinated with the hive because those files are shared. Hosts run `src/` from their `~/bbg/prod` checkout
as systemd services (`deploy/`); `docs/design/code-deployment-model.md`.
