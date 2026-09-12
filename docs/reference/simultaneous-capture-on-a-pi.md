# Running an X310 at 100 MB/s and an RTL-SDR at once on a Raspberry Pi 5

**2026-09-11.** The simultaneous three-way comparison kept overflowing the X310, and the
obvious reading was that the Pi had run out of capacity. It had not. The Pi was at **load
0.08 with three idle cores**. There were three separate faults — two in this code, one in
the host's configuration — and none of them needed different hardware.

| | before | after |
|---|---|---|
| X310 alone @ 25 MS/s (100 MB/s) | overflow at 120 ms | **2 s clean** |
| X310 + RTL-SDR simultaneously | overflow at 120 ms | **4 s clean, both clean** |

## 1. The receive buffer was one packet wide

UHD's `recv()` fills up to `len(buffer)` samples per call, looping over packets **inside
C++**. The code sized that buffer to exactly one packet:

```python
tmp = np.zeros(rx.get_max_num_samps(), np.complex64)   # spp = 364
```

At 25 MS/s that is **68,700 Python calls per second**, each carrying interpreter and numpy
overhead. Sizing it to 250k samples moves the packet loop into C++ and drops the rate to
**100 calls/s** — a 690× reduction, one line changed. That alone took the X310 from
overflowing at 120 ms to running 2 s clean on its own.

Note the packet size is small because the X310's jumbo-frame configuration was lost in an
earlier power cycle: `spp` is 364, not ~1996, even though `eth1` still has MTU 9000.
Restoring it would give another 5.5× of headroom. It is no longer needed, but it is free.

## 2. Every interrupt was landing on core 0

`irqbalance` is not running, so nothing redistributes them. USB3 (the RTL-SDR) and all four
`eth1` queues (the X310 at 100 MB/s) were being serviced on **one core**, with three idle:

```
137: 432703  0  0  0   xhci-hcd:usb3
186: 2424396 0  0  0   eth1-TxRx-0
189: 1464687 0  0  0   eth1-TxRx-3
```

The affinity masks all said `0-3`; the delivery was all core 0. Splitting them — USB to core
1, the NIC queues to cores 2–3 — and pinning each capture process beside its own interrupts
is what makes the two radios coexist:

```sh
echo 1   > /proc/irq/137/smp_affinity_list          # xhci-hcd:usb3  -> core 1
for i in 185 186 187 188 189; do
    echo 2-3 > /proc/irq/$i/smp_affinity_list        # eth1 queues    -> cores 2-3
done
```

**This does not survive a reboot.** Either enable `irqbalance` or install the writes as a
systemd unit if it should be permanent.

## 3. The second radio has to be a PROCESS, not a thread

With the IRQs spread and the buffer fixed, a **threaded** RTL capture still overflowed. UHD's
`recv()` blocks in C++ **holding the GIL**, so the RTL's capture thread is starved no matter
how many cores are available — the cores cannot help a lock. Moving the RTL into its own
`multiprocessing.Process`, pinned to the core carrying the USB interrupts, fixed it.

The process analyses its own capture in place and returns only scalars, so the ~170 MB of IQ
never crosses a pipe.

## Consequences

- **No more CPU is required, and no second host.** A Pi 5 sustains 100 MB/s from the X310
  while an RTL-SDR streams over USB, with both records clean. Splitting reception onto an
  x86 box — which would have put the comb+PPS generator on one machine and the receivers on
  another — is not necessary.
- **A capacity-shaped symptom is not proof of a capacity problem.** Three different faults
  all presented as "the Pi cannot keep up", and the load average said otherwise the whole
  time.
- The earlier note that "12.5 MS/s is safe and 25 MS/s kills the link" was measured on the
  Pi's built-in `macb` NIC *and* with the one-packet buffer. On the i226 with a proper
  buffer, 25 MS/s is comfortable.
