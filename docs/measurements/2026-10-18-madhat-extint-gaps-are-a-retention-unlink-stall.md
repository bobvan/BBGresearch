# 2026-10-18 MadHat EXTINT gaps are a retention-unlink stall on a slow SD card

**Caleb, 2026-10-18. Supporting evidence from the lead's tm2raw split. Fix-queue item 9, fix (10).**
Confidence marks: **[M]** measured, **[D]** derived, **[A]** assumed.

*Amended the same day after the lead's review. Thread 1363793 was mislabeled "kf/serial"; it is the **DiskWriter**. A claim that the reader showed `wait_transaction_locked` inside gaps is withdrawn: all 15 such samples fell outside gaps, on the DiskWriter. Fix 3 was **already done on 2026-10-07**. Added: a third sampler that observes the serial reader directly (evidence 4b), and a NewHat replication (evidence 6).*

## Result

MadHat's bbgld drops or delays UBX-TIM-TM2 rows at about 42 per hour, against about 5 per hour on NewHat. The gaps run 2.5–36 s, and a 36 s one tripped LOCKED→HOLDOVER at 13:34:49Z. The **receiver is fine.** The gaps are a **host-side read stall**. The stall is triggered by the **placer ticker's inline retention `os.unlink`**, which blocks in the ext4 journal on MadHat's SD card while it holds the radio manager's `_lock`.

- The kf/serial thread calls `snapshot_all()` while it holds the global `LOCK`. That call takes `_lock` through `snapshot_schedule()`, so the kf thread stops reading `/dev/ttyACM0` until the unlink returns.
- A short stall delays rows (Type B). A longer one makes the u-blox drop them (Type A).
- **[M] Line-up:** the unlink thread was in D state in **58 of the 59 seconds** that lay inside a gap, and **58 of its 69 D-state seconds** fall inside a gap.
- **[M] The reader, observed directly:** in a third run the serial-reader thread was asleep on a futex (state S, `futex_do_wait`) in **76 of 81** gap seconds, against 11 of 523 outside gaps. In the same gap seconds the ticker was in D inside `unlinkat` in 76 of 81.
- **[M] Replicated on NewHat** (same code, healthier card): both of its gaps in 15 min sit exactly on ticker unlink stalls.

This is a **crystal-independent** bug, in the class Bob allows fixing (`no-software-for-a-poor-crystal`). No HAT change fixes it.

## Conditions

| | |
|---|---|
| host | MadHat (Pi 5), bbgld pid 1363752, code `deploy/2026-10-11n-140-g4daf070`, receiver on `/dev/ttyACM0` |
| storage | `/dev/mmcblk0`, SD card `SB32G`, manufactured 03/2020, ext4 `noatime`, 79% full, about 23 MB permanently in `Writeback` |
| load | NANO1 schedule: `pn511` every 30 s, `watermark-proof` every 300 s (2 × 24 MB `.iq`), `commissioning-survey` every 480 s; `--retention-ttl 600` |
| EXTINT data | `extint-20261013T133808Z.csv`, last 40,000 rows (11.8 h, to 13:42Z 10-18); a gap is a row interval > 2.5 s. ⚠ **MOVED 2026-12-19 (the lead):** `extint-20261013T133808Z.csv` left MadHat's SD card in a disk cleanup and is on gt at `/exp/lead/bbgld-archive/madhat-20261219/extint-20261013T133808Z.csv`, sha256-verified against the host copy before that was removed (`loose.host.sha256` and `archive.log` beside it). |
| sampler | read-only, 1 Hz, run from `/dev/shm`. Per sample: `/proc/diskstats` for mmcblk0, plus every bbgld thread in D state with its tid, `wchan`, syscall number and the file behind arg0. Two runs: 13:45:34–13:55:33Z (no tids) and 13:48:23–14:03:22Z (tids) |
| comparison | NewHat: same card model (`SB32G`), 0 hung tasks in dmesg, about 5 gaps/h |

## Evidence

**1. The receiver kept counting. [M]** There were 498 gaps in 11.8 h, with the 13:31–13:35Z contobs trial excluded.
- **Type A, 279 gaps:** `tm2_count` and `tow` both advance by the gap length N, and the next row arrives with normal latency (median 19.9 ms). The edges happened and were counted, but their messages were lost.
- **Type B, 219 gaps:** the count advances by 1 and the next row arrives 1.5–21 s late. The message was read late.
- The lead's tm2raw split over about 22 h agrees: 531 stalls with rcvTow continuous and latency up to 25.7 s, and 466 rcvTow jumps with numMeas unchanged.

**2. The whole bbgld state lock stalls, not the host. [M]**
- The long gaps end within 1–2 s of `do_GET` `BrokenPipeError` tracebacks from 127.0.0.1:

  | gap end | traceback |
  |---|---|
  | 13:31:56 | 13:31:55 |
  | 13:34:25 | 13:34:23 |
  | 13:34:50 | 13:34:49 |
  | 13:39:26 | 13:39:25 |

- Those are `/api/state` clients that gave up while waiting on `with LOCK:` (bbgld.py around line 2560).
- Unrelated processes (a 20 s `sudo journalctl` poll) kept running through every gap, so the host itself was not frozen.

**3. The card stalls. [M]**
- dmesg shows four hung tasks:
  - 10-16 21:10;
  - 10-17 11:26, 11:28 and 11:30, by the `dmesg -T` clock, which is loose. These three are one kworker, `mmc_rescan`, blocked in `__mmc_claim_host` for more than 362 s.
- During the samplers, bursts show `io_ticks` at about 1000 ms per second, meaning the card is 100% busy.
- bbgld had at least one thread in D state in **40% of seconds**.

**4. Which thread makes a gap. [M]** (second sampler, 9 gaps, 59 gap-seconds)

| tid | what it was doing in D | D seconds | of them in a gap |
|---|---|---|---|
| 1363799 | `unlinkat` (nr 35): `do_get_write_access`, `__lock_buffer`, `do_unlinkat`. This is the ticker's retention unlink | 69 | **58** |
| 1363793 | `write` (nr 64) to `tm2raw` (184), `gnss-shadow` (42) and the `extint` csv (20), plus `renameat` (nr 38) of `kf-checkpoint.json.tmp`. This is the **DiskWriter** (bbgld.py:121–151): every timing-path write is enqueued to it, and the queue never blocks the caller | 332 | 53 |
| 1363794 | `write` to `shadowkf*.csv` | 59 | 0 |

- The DiskWriter's stalls do not block the reader, which only enqueues. Only 8 of its 38 stalls of 3 s or more were followed by a gap or a late row, and it sits in D for up to 26 s outside gaps with no harm. It is in D during gaps because the same card stall hits it too [D].
- The unlink thread is close to both necessary and sufficient.
- This sampler records only D-state threads, so it cannot see a reader asleep on a lock. That is observed directly in 4b.

**4b. The serial reader during gaps. [M]** A third run, 14:3x–14:5xZ (15 min, 12 gaps: 10 Type A, 2 Type B, 3–26 s), recorded **every** bbgld thread's state, `wchan` and syscall each second. The serial reader is tid 1363797: in `pselect6` (nr 72) with nfds 10, i.e. pyserial waiting on fd 9, `/dev/ttyACM0`.

| thread | inside gaps (81 s) | outside gaps (523 s) |
|---|---|---|
| reader 1363797 | **S `futex_do_wait` 76**, pselect 4, sleep 1 | pselect 484 (+9 R, +5 running), futex 11 |
| ticker 1363799 | **D in `unlinkat` 76** (do_get_write_access 57, __lock_buffer 10, wait_transaction_locked 7, do_unlinkat 2), sleep 5 | sleep 508, D in `unlinkat` 12 |
| DiskWriter 1363793 | D 59, idle futex 17 | idle futex 342, D 153 |
| main / HTTP 1363752 | poll 80 | poll 522 |

During a gap the reader is not blocked in the kernel; it is asleep on a **Python lock**, while the ticker holds `_lock` inside `unlinkat`. That fits the chain `snapshot_all()` (under `LOCK`) → `snapshot_schedule()` → `_lock`. The specific lock is inferred from the code path [D]; that the reader is waiting on a lock rather than the disk is [M].
- The first sampler, without tids, agrees: all 4 of its gaps were D-covered, but 39 of its 43 D-state episodes (up to 15 s) made no gap.

**5. Load link: pre-registered test. [M]**
- The test was written down, with its sha256 recorded, before the data was looked at.
- Method: a Rayleigh test of gap-onset phase on the UTC grid (the placer is UTC-gridded), at p < 0.005 per period (Bonferroni over 2).
- **pn511, 30 s:** n = 498, R̄ = 0.31, **p = 1e-21**. Onsets fall in phase 10–30 s (bins 98 / 215 / 185).
- **watermark-proof, 300 s:** R̄ = 0.18, **p = 4e-8**, weighted to the first half of the cycle.
- Uniformity is rejected at both periods. That fits expiry at capture + 600 s keeping the capture cycle's phase [D].

**6. Replicated on NewHat. [M]** Under the lead's standing contobs load, 14:0x–14:2xZ (15 min, bbgld pid 328031, same card model, healthier: median `io_ticks` 0.008 s per s, busy above 0.9 s per s in 12.7 % of seconds):
- Two gaps, both Type B, 7.6 s and 4.4 s long.
- Each sits exactly on a ticker `unlinkat` stall (tid 328070) of 7 s and 4 s. A third, 2 s ticker stall made no gap over 2.5 s.
- The DiskWriter (tid 328064) was in D for 78 s and caused no gap.
- So both hosts have the same trigger. The cards differ only in how often, and for how long, the unlink stalls. Standing contobs is a bystander.

**7. No fixed buffer threshold. [M]** Late (B) and dropped (A) gaps overlap over 3–21 s:

| stall (s) | 2–3 | 3–4 | 4–5 | 5–6 | 6–8 | 8–12 | 12–40 |
|---|---|---|---|---|---|---|---|
| B (late) | 42 | 32 | 35 | 23 | 27 | 16 | 10 |
| A (dropped) | 0 | 18 | 49 | 46 | 71 | 66 | 29 |

Stall length is the late-row latency for B and the count advance for A. There is no single length, or bytes-until-drop figure, at which delay becomes loss. If the drop is a byte limit, the byte rate varies [D].

## Fix result (added 2026-10-18 17:50Z): the prediction held

**[M] Zero gaps on both hosts in the first hour after fix 1+2**, same metric (a row interval > 2.5 s), same cards, same schedules.

| host | before (10:38–16:38Z, 6 h) | after | expected after, at the old rate |
|---|---|---|---|
| MadHat | 267 gaps = 44.5/h, longest 36.0 s | **0** in 3774 rows, 16:45:11–17:48Z (1.05 h) | ~47 (Poisson P(0) ≈ e⁻⁴⁷) |
| NewHat | 36 gaps = 6.0/h, longest 34.0 s | **0** in 3510 rows, 16:50:05–17:48Z (0.97 h) | ~5.8 (P(0) ≈ 0.3 %) |

- **Deploy and windows.** The fix shipped as `deploy/2026-10-18a` (c6ca5bc), Bob's go. Restarts were MadHat 16:44:26Z and NewHat 16:46:04Z. NewHat's window starts at 16:50:05Z, when the standing contobs segment resumed, so its load matches the baseline. 16:46–16:50Z had no contobs and a worker-respawn churn, and is excluded.
- **Strength of the result.** MadHat's is decisive. NewHat's is strong but small-number: one hour against a 6/h rate.
- **The card stalls have not gone away; they have moved.** The DiskWriter's slowest single job reached **23.8 s** on MadHat and 9.1 s on NewHat. disk_queue was 11 at one read, with 0 dropped.
  - That latency now lands on log lines and unlinks, which carry no timing, instead of on the TIM-TM2 reader.
  - So HAT item 6's storage line stands.
- **Still reachable by an SD stall** (post-campaign queue): `schedule.reload()` reads a file under `_lock` on every tick.
- **Not part of this test.** A kept-raw spool cap (7 d or 2 GB, ≤ 300 MB / 50 files per pass) followed at 17:48–17:49Z as `deploy/2026-10-18b`. It restarted both hosts again, so later gap counts start a new segment.

## Fix (queued as post-campaign item 10; deploying it is Bob's call) — DEPLOYED 2026-10-18 16:44Z/16:46Z, result above

1. **Move the retention unlink off the ticker and outside `_lock`, onto the DiskWriter**, as `sweep_spool` already is. That function's own comment records the same failure class on 2026-10-07: an inline sweep caused "EXTINT lost → HOLDOVER on both hosts". The `self.retain` loop in `tick()` was left inline. **This is a fix for both hosts.**
2. **The reader must not take a lock-taking manager snapshot while it holds `LOCK`**: copy without the lock, or take it outside `LOCK`. This is the defense in depth against the next slow operation someone puts under `_lock`.
3. ~~Move the reader's writes to the DiskWriter.~~ **Already done on 2026-10-07** (DiskWriter, bbgld.py:121–151).

**Prediction:** fix 1, plus fix 2 for good measure, gives a gap rate near zero on the same card under the same load. The reader is waiting on a lock, not on the disk, so the journal path does not reach it.

**For the BBG clock design (Hardy, HAT item 6):**
- **Storage applies to NewHat too**: it runs the same trigger, and its card is only faster.
- **TIMEPULSE → SDP2 EXTTS** is the right root defense for phase. The edge is latched in hardware, and the kernel queues EXTTS events (queue depth [A], to verify), so a stalled reader loses nothing.
- **Back-filling late TM2 rows by rcvTow** rescues Type B only. Type A rows are gone at the receiver.
- **A separate port for timing vs RAWX** raises the drop threshold; it does not remove it. During a stall the host reads nothing.
- **Storage:** spec an endurance-rated card or Pi 5 NVMe, not a consumer SD. NewHat runs the same card model and is healthy today, so treat it as the same risk.

## Open

- Whether the card itself is degrading or is just slow under this write load. The first hung task fits the gap onset (≥ 10-16 20Z), but that is one coincidence. `mmc` health is not readable on this card.
- ~~Gap rate after fix 1.~~ **Answered:** 0 gaps in the first hour on both hosts (see *Fix result*). A longer window would tighten NewHat's small-number result.
