# 2026-10-03 — MadHat's ts2phc silenced by `establish()`: the release helper borrowed EXTTS channel 0

**Measured 2026-10-03 03:01:57–03:06Z by Survey (readback, journal count) and the lead (mechanism, confirmation).**
*Conditions:* MadHat (FoB0 lab), i210 PHC disciplined by `ts2phc -s generic -c eth1` from the GNSSDO+ PPS on **SDP2 =
EXTTS channel 0** (`ts2phc.pin_index 2`, `ts2phc.channel 0`, pid 24694, 10 d up). Survey held `comb` and `rtl-BBG1` and
called `require_signals.establish('/dev/ptp0', 32000.0, 1.0)` with default pins, per RULE 2, before a two-site overnight.

## What happened

| | before (02:51Z, and immediately before the call) | after (03:01:57Z) |
|---|---|---|
| pin table | `2 0 / 2 1 / 1 0 / 0 0` | **`2 0 / 2 1 / 0 0 / 0 0`** — SDP2 → NONE |
| ts2phc journal | 1–2 lines/s, `s2`, offset ±15 ns | **0 lines in 12 s** (Survey, 03:03:13–25Z); **0 in 60 s** (lead, 03:05Z) |
| last lines | — | `968813`/`968814`: the two seconds of the re-arm |
| error words | — | **none** — the `ts2phc-silent-failure` signature exactly |
| PHC − REALTIME | — | +36.999424 s (03:03Z), +36.999431 s (03:05Z): free-running on last adj +27.989 ppm, no step |

**MadHat was not a GNSS-disciplined reference from ~03:02Z** until the remedy below is applied. No capture was live.

## Mechanism — read from the code, and it predicts every row above

`establish()` releases pins 0 and 1 by calling `sdprelease.py --pin N`. `sdprelease`'s trick for clearing the i210's
cumulative `TS_SDPn_EN` output bit is to **mux the pin to EXTTS on `--extts-chan`, enable that channel, disable it, drop
the pin to NONE** — because `igb_pin_extts()` is the only driver path that clears the bit. Its default was **`--extts-chan
0`**. Two consequences, both in the kernel's PTP core and the igb driver, neither in any of our code:

1. **One pin per (function, channel).** `ptp_set_pinfunc` demotes whichever other pin already holds `(EXTTS, 0)` to
   `NONE`. That pin was **SDP2**. Hence the table.
2. **The "disable EXTTS ch0" step is a hardware write** — igb clears the channel's enable in `TSAUXC`. That was the
   request ts2phc held. Hence zero events. ts2phc does not error on no events; it waits.

So *"establish() touches pins 0 and 1 only"* — which the lead told Survey as condition (1) of the go-ahead, read off
the loop `for pin in sorted({comb_pin[0], pps_pin[0]})` — was **true of the pins it NAMES and false of the pins it
TOUCHES**, because the helper underneath borrows a channel. It had never fired on NewHat, whose servo (`tm2servo`) reads
the F9T over serial and uses no EXTTS. The first host with ts2phc on EXTTS ch0 is the first host it could bite.

A second defect made the first invisible: `establish()` ran the helper with `capture_output=True` and **never read the
exit status or output** — had `sdprelease` refused, `arm()` would have proceeded anyway. The computed-then-dropped family.

## Remedy (specified; execution is Bob's decision — the lead's session was denied the remote write)

1. `echo "1 0" > /sys/class/ptp/ptp0/pins/SDP2` — put the table back (necessary first: a re-request with no pin
   assigned to EXTTS ch0 is refused).
2. `systemctl restart ts2phc` — the owner re-issues its own EXTTS request, which re-enables the channel in hardware.
   The table write alone does **not** restore events (consequence 2 above).
3. Verify: `s2` lines resuming at 1–2/s with small offsets; PHC − REALTIME ≈ +37.000; pins `2 0 / 2 1 / 1 0 / 0 0`.

**Risk weighed:** a ts2phc restart steps the PHC only above linuxptp's default `first_step_threshold` of 20 µs (the
config sets none); a lab-temperature PHC coasting minutes on a converged adj is off by ~1 µs at most. If it does step,
the frequency-mode PEROUT (SDP1 comb) dies with sysfs still reading `2 1` — so **re-prove comb AND PPS from the RF on
BBG1 before anything launches**; the fix for a dead comb is a second `establish()`, now safe (below).

## Tool fix — committed with this page, selftests green, NOT yet on any host

- `tools/sdprelease.py` reads the pin table and `n_ext_ts` **before any state-changing ioctl**, borrows the first
  EXTTS channel **no other pin holds**, and **refuses** (exit non-zero, nothing changed) if none is free or if an
  explicit `--extts-chan` names a held channel. Pure function `choose_free_extts_chan()`; `--selftest` runs it on
  tonight's MadHat table (refuses ch0, borrows ch1), NewHat's (ch0 free), both-held (refuses, names both holders),
  and the self-held case. `-h`/`--selftest` are intercepted before the device is opened.
- `tools/require_signals.establish()` checks the helper's exit status, **aborts before arming** on a refusal with the
  helper's own words, passes `release_extts_chan=` through, and returns `release_log` in its dict.
- **Deploy to MadHat and NewHat is still to do** (`tools/codedrift.py`); until then the host copies carry the ch0 default.

## Lessons, in the form the record uses

- **A tool that enforces RULE 2 can violate it one layer down.** `establish()` sets the state its caller depends on and
  silently displaced the state a *different* owner depended on, because it did not read the table it was about to
  write into. Setting is not enough; **read what you displace**.
- **"Only pins N" is a claim about a NAME, not a mechanism.** The lead gave it as a verifiable condition; Survey's
  readback falsified it in one call. The readback-after-every-transition rule did its job; the go-ahead's reasoning did not.
- **A kernel reassign-on-conflict is a side effect no grep of our code finds.** The conflict rule lives in `ptp_chardev.c`.
- Survey's liveness test was the right one and the lead's first reading of it ("still steering") was wrong: two lines in
  5 s were the tail, not a rate. **Count lines over a fixed window; never infer a rate from two timestamps.**

## ⚠ AMENDED 2026-10-03 12:03Z — the hardware half is PROVEN on MadHat against a live ts2phc (Survey, measured)

Fixed copies deployed to both hosts earlier (md5 `sdprelease.py` 3a0dae03b512, `require_signals.py` e618cd909435, matching
the worktree; selftests green on the merge). After run10 ended and with every radio FREE, under the `comb` and
`rtl-BBG1` locks, Survey ran `establish('/dev/ptp0', 32000.0, 1.0)` with default pins — the exact call that silenced
ts2phc at 03:01:57Z — and counted:

| | before | after |
|---|---|---|
| pins | `2 0 / 2 1 / 1 0 / 0 0` | `2 0 / 2 1 / 1 0 / 0 0` — **SDP2 untouched** |
| ts2phc journal lines in 15 s | **32** | **32** (the defect gave **0** here) |
| ts2phc last | — | offset 7 ns `s2`, freq −27335 |

`release_log` for both pins: *"pin table: SDP0=PEROUT ch0 SDP1=PEROUT ch1 SDP2=EXTTS ch0 SDP3=NONE; EXTTS ch1 is free
(busy: ch0=SDP2); pin N: mux → EXTTS chan 1; … EXTTS enabled (v1, flags 0x1) → TS_SDPn_EN cleared; EXTTS disabled; pin N
→ none. Output genuinely released."* So the helper read the table, borrowed **channel 1**, and the channel ts2phc holds
was never disabled — the selftest's blind half, now measured. **Detail worth knowing:** this igb rejects the v2 EXTTS
request flags (0xb, 0x3) with `EOPNOTSUPP`; the helper's fallback to the **v1 ioctl, flags 0x1**, is the path that
actually clears the bit on this driver.

**Consequence noticed:** MadHat's SDP0/SDP1 were re-armed at 12:03Z, so **its comb epoch moved**; nothing was live
(run10 ended 12:02Z, all radios FREE), pins left defined. This closes the incident: mechanism found, fix deployed, fix
proven on the hardware it was written for, and the comb proven from the RF afterwards is Survey's standing practice.
