# AMENDMENT-2 (capture-timing gate), post-capture, before any CT timing is scored. Survey, 2026-11-06.
Found by a diagnostic (gtypes.py, a group-type census; it confirms the CT decoder misses no 4A group): in 7 of 10 windows
(93, 97, 99, 101, 103, 105, 107) the per-callback host times fell behind the sample count. The fitted rate is off by
−0.7 % to −6.9 %, and the median-minus-minimum latency is 0.5–2.5 s. libusb's 16 × 256 KiB buffers hold 1.7 s, so samples
were almost certainly dropped, and both the sample-time line and every CT time in those windows are invalid. Windows 89,
91 (re-capture) and 95 are clean: rate within 2.3 ppm, spread < 0.25 ms. Likely cause: writing to the SD card from the
callback thread.
Rule:
- A window passes the TIMING GATE iff abs(fitted rate − nominal) ≤ 10 ppm AND the median-minus-minimum latency ≤ 50 ms.
- Windows that fail are RE-CAPTURED with the same settings (19.7 dB; 91.0 stays at 3.7 dB) to /dev/shm on TimeHat, each
  pulled to gt and deleted before the next.
- CT timing is scored only from windows that pass. Failed originals are kept for the group-type census and are reported
  as failed, not scored.
- A re-capture that fails again is reported as failed.
