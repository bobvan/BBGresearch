# Rev A interface v1.0: HAT ↔ injector, and HAT ↔ Pi

**Hardy, 2026-11-03. Status: FROZEN 2026-11-03 as v1.0** (approved by the lead, Caleb and Survey, with their changes folded), **except I1** (u.FL + clips vs MMCX), which is Bob's and does not change any pinout. Step 2 of `rev-a-five-board-build-plan.md`. Once
frozen, the HAT and the injector are designed in parallel against this page and nothing else. A change after the freeze
is a version bump of this page, with a change notice.

Marks: **[DS]** datasheet, **[D]** derived, **[A]** assumed or to be checked. Source items point at
`hat-and-injector-architecture.md` (HAT items 1–11; injector items and the "antenna port" and "two RTL-SDRs" sections).

## 1. Electrical conventions for every edge that crosses between boards

- **3.3 V LVCMOS only.** No 5 V signal crosses between the boards or reaches the Pi or the GNSS module [DS: the i210 SDPs
  and u-blox inputs are not 5 V tolerant; `logic-level-interfaces.md`].
- **Every watermark edge leaves the HAT from a dedicated driver** with a series source termination (33–47 Ω, chosen
  with the driver part). It travels a 50 Ω coax and arrives at the injector into a **DC-blocked ~50 Ω input**: the DSA
  and tap network. ⚠ *Corrected 2026-11-03 (Caleb):* that is true only with a **50 Ω resistive shunt at each DSA's
  output** (injector I-WM-1/3/3a). Without it a PE43711 driving a C0G or two 1 kΩ taps is unterminated, so the line
  would be source-terminated only. With the shunts, it is matched at both ends and neither rings nor reflects (HAT
  item 6, injector item 7).
- **There is no active buffer at the injector's coax inputs.** The HAT drivers are the only active elements in the
  watermark path. An injector-side buffer would add a nonlinearity and a delay ahead of the injection node (Caleb,
  2026-10-14). This **supersedes** the rev 2 "Schmitt receivers on the coax inputs" deferral (REV2-NOTES): the
  Schmitt input stage moves to the HAT, between SDP0/SDP1 and the drivers (HAT item 6).
- **Off is driven LOW, never high-Z, never released** (RULE 2; HAT item 3). It applies to every coax output and to the
  LF section's off state.
- **No DC path to ground anywhere on a PPS or comb destination** (injector item 7).

## 2. Coax between the boards

All five are the **same cable assembly**: u.FL to u.FL, **20 cm, 1.13 mm micro-coax, one vendor series**, cut length
held to ±1 cm (≈ ±48 ps at velocity factor ≈ 0.7) (HAT item 11). They are **captive**: a u.FL retention clip on every
mated pair at minimum, dressed and tied down (antenna-port requirement 2).

| net | HAT source | injector destination | signal | rev A fit |
|---|---|---|---|---|
| **PPS** | SDP0 branch "INJ" (matched set; HAT item 11) | PPS input → DC block → PPS DSA → 4.7 nF C0G → taps | 1 Hz, 50 % | fitted |
| **COMB** | SDP1 via the comb gate (its own package; HAT item 11) | comb input → series-C HP → comb DSA → split → taps | 32 kHz square (arm B) | fitted |
| **LF_COMB** | divider bank, both-edge ÷5, PPS-synchronous reset (HAT item 4) | LF injection resistors into each TIA summing node | 6.4 kHz square | fitted; injection R DNP |
| **ADC_CLK** | SDP1 buffer (arm A, SDP1 = 800 kHz) | LF ADC clock select 0 Ω | 800 kHz | footprints only (DNP) |
| **REF_25M** | TCXO copy buffer (HAT item 2) | Si5351 reference | 25 MHz | footprints only (DNP) |

**I1 DECIDED 2026-11-14 (Bob): u.FL.** The limited mating life does not matter, since the jumpers are mated once and the test-point pairs are meant never to be used, and the small footprint is a benefit. Retention clips stay as an unpopulated option. The question as it was put: **(I1)** u.FL plus retention clips (cheap; Bob's 10-20 cabling) against MMCX, which antenna-port
requirement 2 prefers. Recommendation: u.FL plus clips for rev A, because a five-board learning build is exactly where
cheap, re-matable jumpers pay off.

### Connectors that leave the enclosure (not between the boards)

| connector | board | via | note |
|---|---|---|---|
| PPS OUT | HAT u.FL | 20 cm u.FL → SMA-female bulkhead, **same coax** as above | behind the PPS-out gate (HAT item 10) |
| GNSS antenna | HAT | SMA edge, u.FL alternative | active-antenna bias (H-GNSS-6) |
| ANT_L, ANT_U | injector | SMA, panel; **F-connector option on ANT_U** (Survey) | 50 Ω; 75→50 Ω pad DNP (I-LEG-3 tradeoff) |
| SDR_L, SDR_U | injector | SMA (u.FL alternative) to the dongles | |
| LF loop A/B | injector | 2-pin locking connector per channel [A, part to choose] | rod leads short; screen to the board ground |
| LF analog out | injector | SMA, DNP | after the AM low-pass (LF item 5) |
| SDR clock out ×3 | injector | u.FL, DNP | Si5351 option |
| Ethernet/PoE | HAT | magjack | |
| 12 V DC | HAT | DNP barrel or 2-pin | indoor builds |

## 3. The ribbon: 2 × 8, 1.27 mm, keyed, ≤ 15 cm

Unchanged from the architecture page, which has carried it since 10-07:

| pin | net | pin | net |
|---|---|---|---|
| 1 | +5V_RAW | 2 | +5V_RAW |
| 3 | GND | 4 | GND |
| 5 | I2C1_SDA (GPIO2) | 6 | I2C1_SCL (GPIO3) |
| 7 | GND | 8 | INJ_INT_N (expander → Pi) |
| 9 | ADC_SCLK | 10 | ADC_CS / CNV (arm B) |
| 11 | ADC_SDO_A | 12 | ADC_SDO_B |
| 13 | GND | 14 | ADC_SDI |
| 15 | INJ_RESET_N (expander + ADC) | 16 | GND |

- **Power:** +5V_RAW on two pins. The injector draws ~1 W (~200 mA) [A], well inside two 1.27 mm conductors. It is
  regulated locally on the injector (LC filter, then LDOs), so the injector's floor does not depend on the HAT's rails.
- **I²C over the ribbon:** about 15 cm, with the HAT's pull-ups (the Pi's 1.8 kΩ on GPIO2/3 [A] plus none on the
  injector). Standard mode, 100 kHz.
- **ADC_SDO_B is a spare conductor in rev A** (checked 2026-11-03, below). The LF ADC must deliver both channels on
  **one SDO line**, through a serial or daisy-chain output mode, on SPI0. That is a constraint on D7.

## 4. I²C address map (bus I2C1, GPIO2/3)

| addr | device | board | note |
|---|---|---|---|
| 0x20 | TCA9535 GPIO expander | injector | every DSA LE/CLK/DATA, filter and branch selects, LF power, ADC XO enable |
| 0x40 | INA226 power monitor | HAT | |
| 0x48 | TMP117, oscillator island | HAT | |
| 0x49 | TMP117, outside the island slots | HAT | DNP |
| 0x50 | 24LC32 board EEPROM: ID, DSA delay tables, stepped pad values | injector | |
| 0x60 | Si5351A | injector | DNP |
| 0x68 | DS3231-class RTC | HAT | |

**Each device has one owner** (the lead): the TCA9535 through the kernel `gpio-pca953x` driver **or** raw I²C from
bbgld, never both; the DS3231 to the kernel RTC driver; the INA226 and TMP117s to hwmon (HAT H-SW-8).

No collisions. The HAT+ ID EEPROM sits on **I2C0 (GPIO0/1) alone**, so its usual 0x50 does not collide with the
injector's 24LC32.

## 5. Pi 40-pin GPIO allocation (BCM numbers)

**Rule: every output that enables something has an external pull to its SAFE state**, so the Pi's reset-default pulls
and a booting or crashed host cannot enable it (HAT items 3 and 10). The only exception is GNSS_PWR_EN, whose safe state
is ON.

| GPIO | function | dir | safe/default state, by external pull | source |
|---|---|---|---|---|
| 0 / 1 | HAT+ ID EEPROM (I2C0) | — | — | HAT+ spec |
| 2 / 3 | I2C1 SDA / SCL | — | pulled up | §4 |
| 4 / 5 | UART2 TX / RX ↔ GNSS UART2: **bulk** (RAWX etc.) | — | — | HAT item 6 (timing alone on UART1) |
| 6 | PPSOUT_HEARTBEAT | out | none needed: no static level enables | HAT item 10 |
| 7 | PPSOUT_GATE_Q (readback) | in | — | HAT item 10; needs `spi0-1cs` to free CE1 |
| 8 | ADC_CS / CNV (SPI0 CE0) | out | high (deselected) | ribbon 10 |
| 9 | ADC_SDO_A (SPI0 MISO) | in | — | ribbon 11 |
| 10 | ADC_SDI (SPI0 MOSI) | out | — | ribbon 14 |
| 11 | ADC_SCLK (SPI0 SCLK) | out | low | ribbon 9 |
| 12 | TCXO heater PWM (DNP heater) | out | **low = heater off** | HAT item 2 |
| 13 | spare PWM | — | — | |
| 14 / 15 | UART0 TX / RX ↔ GNSS UART1: **timing only** (TIM-TM2, NAV-TIMEUTC) | — | — | HAT item 6 |
| 16 | PPSOUT_KILL_N | out | **low = gate cleared** | HAT item 10 |
| 17 | GNSS_PWR_EN (module VCC load switch) | out | **high = module ON** | HAT item 6a |
| 18 | GNSS_RESET_N | out | high = run | HAT item 6a |
| 19 | spare (~~ADC_SDO_B on SPI1 MISO~~: SPI1 claims GPIO16–21, colliding with the rows above) | — | — | checked 2026-11-03 |
| 20 | PPS_INT_EN: the internal SDP0 branches (INJ, EXTINT) | out | **low = driven low** | HAT item 3 (enable only after `establish()`) |
| 21 | COMB_GATE_REQ (to the comb gate's FF D) | out | **low = comb off** | HAT item 11 |
| 22 | COMB_GATE_Q (readback) | in | — | HAT item 11 |
| 23 | LF_COMB_EN (divider bank output enable) | out | **low = LF_COMB driven low** | LF item 4 |
| 24 | INJ_INT_N | in | pulled up | ribbon 8 |
| 25 | INJ_RESET_N | out | **low = held in reset** | ribbon 15 |
| 26 | STATUS_LED (health key; DNP LED) | out | low = off | HAT item 6, node storage |
| 27 | spare | — | — | |

**Checked 2026-11-03, against the Raspberry Pi firmware's `overlays/README` (read on clkPoC3, 2025-09 build) [DS]:**
- `uart2-pi5` puts UART2 on **GPIO4/5**, Pi 5 only. Its CTS/RTS on GPIO6/7 are off by default, and stay off here.
- `spi0-1cs` keeps CS0 on GPIO8 and **frees GPIO7**.
- SPI1's default chip selects are CE0 = GPIO18 (and CE1/CE2 on 17/16), and its data and clock are 19–21. **So SPI1
  cannot be used without moving five assignments above, and it is not used.** ADC_SDO_B is dropped (§3).
- **UART0 on GPIO14/15:** the Pi 5 base DTB has `uart0` **on by default**, and `uart0_console` (the kernel boot
  console moved onto pins 8/10) **off by default** (2712 only). The image must keep it off and run no getty there
  (HAT H-SW-5).
- **Still [A]:** what a GPIO line does when bbgld crashes: whether it keeps its last value or reverts to the pulls
  (HAT H-SW-9, a fired test).
- **Still [A]:** the Pi 5's reset-default pulls, believed to be GPIO0–8 up and 9–27 down. The external pulls in the
  table are sized (10 kΩ) to override either, so the safe states hold whichever is true.

## 6. On-HAT timing nets (not interface, listed so both boards agree on what arrives)

- **SDP0** → Schmitt → **three matched branches** in one multi-gate package and one driver package: INJ (coax PPS),
  EXTINT (GNSS pad 51), PPS OUT (behind the PPS-out gate) (HAT item 11).
- **SDP1** → Schmitt → **comb gate in its own package** (same type and lot, adjacent) → driver → coax COMB. Also SDP1 →
  divider bank → LF_COMB, ADC_CLK (DNP), and ÷32000 → SDP3.
- **SDP2** ← GNSS TIMEPULSE (TP1). It is routed apart from EXTINT, and nothing else loads it (HAT item 6).
- **SDP3** ← comb readback ÷32000, reset on PPS (HAT item 5). A 0 Ω alternative takes the external cross-connect u.FL
  instead; the two are exclusive per build.

## 7. Open items that block the freeze

| # | item | who |
|---|---|---|
| I1 | ~~u.FL + clips, or MMCX, for the board-to-board coax~~ **DECIDED 2026-11-14: u.FL** | Bob |
| I2 | ~~the GPIO alternate-function checks in §5~~ **done 2026-11-03**, except the default pulls [A], which the external pulls make moot | Hardy |
| I3 | ~~ADC_SDO_B: depends on the LF ADC part~~ settled: one SDO line on SPI0, as a constraint on D7 | — |
| I4 | review: ~~Caleb (§1, §2, §6), the lead (§5 against bbgld and `establish()`), Survey (§2's external connectors)~~ **all three approved with changes, 2026-11-03; the changes are folded** | hive |
