# The N210 captures real RF but has a ~320-transaction session budget (2026-08-31)

**Conditions.** USRP **N210 r4**, WBX + Simple daughterboard, serial E9R24N5UP, IP 192.168.10.3 (not the
192.168.10.2 factory default). EEPROM `hardware` = **2577** = 0x0A11 = USRP_N210_R4, so
`usrp_n210_r4_fpga.bin` is the correct image. FW 12.4 / FPGA 11.1, flashed and verified. Graduated from
memory 2026-09-25.

## It works — it just cannot run long

The N210 captures genuine RF: tuning 90.9 MHz (5 kW, ~2 miles) showed a ~200 kHz FM hump **+31 dB above
the band edges**, with total power tracking gain 0 → 20 dB and compressing by 40 dB.

**Antenna ports.** Measured RX2 against TX/RX with the same antenna: **RX2 is +4.6 dB total and +2.9 dB on
the station hump**, because TX/RX pays the T/R-switch insertion loss. **Use RX2.** Receiving on TX/RX is
safe — UHD never keys the transmitter unless a program issues a TX stream.

⚠ **With NO antenna, RX2 still shows a +24.6 dB hump at 90.9 MHz** — a nearby high-power FM
transmitter couples straight into the board. **Do not mistake that for an antenna signal.**

## The defect, characterised precisely

The device allows roughly **320 control transactions per session**, then permanently stops answering
unicast for that session. A new process works again. Measured by pacing:

| pacing | died at | elapsed |
|---|---|---|
| 0.05 s | op 11 | 1.05 s |
| 0.50 s | op 11 | 6.00 s |
| 2.00 s | op 11 | 22.01 s |

**Same op count across a 21× span of wall time** — so it is a **transaction budget, not a clock.** It
counts underlying transactions rather than API calls: `set_rx_rate` 32 ops, `set_rx_gain` 11,
`set_rx_freq` 8 (heaviest). UHD's failing sequence numbers land at **318–327 every run**, and **the
constructor alone spends ~307 of the ~320.**

## Why that caps captures at ~5 ms

Streaming needs periodic flow-control ACKs, which need control transactions — and the budget is gone
before the first one comes due. So the device streams ~4–5 ms and stops: **5445 samples at 1 MS/s
(15 frames × 363) and 726 at 200 kS/s (2 frames)** — the **same time, not the same frame count**, which is
what identifies flow control as the stalling mechanism rather than a buffer limit.

**Max usable capture ~5 ms.** Not enough for BBG phase work, which needs seconds. Root cause localised;
fix not found. The board was replaced by the X310.
