# Indoor holdover clock: what to buy (survey, 2026-10-11)

**Hardy, 2026-10-11; research only, nothing ordered.** Requested by Bob through the lead, for the architecture in
`docs/design/rooftop-clocks-and-indoor-holdover.md`. Bob's brief: these are common in telecom and probably not cheap,
with extra credit for last year's model at a bargain on eBay. The web legwork was done by a research subagent; the
framing, the derived notes and the edits are Hardy's. Prices and listings are as seen on 2026-10-11 and go stale.

## What plain BMCA can and cannot do for us [D]

This decides how much the "how it picks" column matters.
- **Plain BMCA ranks masters by their announced `clockClass` and accuracy.** So a rooftop clock that **fails loud**
  (announces a degraded class in holdover, or after a GNSS restart until re-referenced) drops out even under BMCA.
  That is why the rooftop page requires fail-loud.
- **What BMCA cannot catch is a clock that announces "locked" while wrong.** The measured case is the HAT item 6a GNSS
  restart step: ±75 ns, unflagged by the receiver. Only comparing the inputs against each other (or against the holdover
  oscillator) catches that. That is the case for a box that votes or merges, or for doing the comparison ourselves.

Requirement: (a) two or more PTP client inputs, ideally merged, or selected with falseticker/outlier rejection rather than plain BMCA; (b) an OCXO or Rb oscillator with a stated holdover spec; (c) PTP served out to the site.

Tags: **[DS]** = read in a datasheet actually downloaded (URL given). **[F]** = from a search-engine summary of a vendor page, marketing copy, or a forum. The page itself could not be opened. **[?]** = unverified.

**How far the search got.** Microchip's site returned 403s, Meinberg refused connections, and eBay blocked both direct fetches and WebFetch. So the Microchip datasheets were read from mirrors (ww1.microchip.com, milexia, marubun). Every eBay price comes from search-result snippets and is **[?]** until someone opens the listing. "Date seen" means 2026-10-11, in the search index.

## Summary table

| Model | PTP *inputs* and how it picks | Oscillator: holdover spec | PTP out | New price | Used |
|---|---|---|---|---|---|
| **Microchip TimeProvider 4100** | **Up to 3 PTP timeReceiver inputs, "IEEE 1588 2.1 2019 majority vote"** [DS]. Sold as APTS backup to GNSS. | OCXO: 1.5 µs at 16.5 h. Super OCXO: 1.5 µs at 52 h. Rb: 1.5 µs at 4.3 d [DS] | 8 ports, G.8265.1/8275.1/8275.2/Default, 1000 clients [DS] | not found | none found |
| **Microchip TimeProvider 4500** | All TP4100 v2.3 features, so the same 3-input majority vote (inferred) [DS/F] | Same table as the TP4100 [DS] | 2 RJ45, 4 SFP+, 2 SFP28 (25G) [DS] | not found | none (too new) |
| **Microchip TimeProvider 5000** (EOL 2025-11-30) | Primarily a GM. No PTP input found in the doc read [?] | Quartz or Rb IOC, no number found [DS: marubun] | up to 2000 clients [DS] | EOL | $6,520 complete with warranty (eBay); $4,728 (SPW); $250 chassis only [?] |
| **Microchip SyncServer S600/S650** | "PTP Input" licence: "primary time reference or ... backup reference in the event of GPS signal loss" [F]. Number of PTP inputs not stated; probably one [?]. Picks by priority [F] | Rb: <1 µs over 24 h (S600) [F]. OCXO figure not found | 4 GbE ports (+2×10G on the S650), PTP GM [F] | S650 base **$6,811.92 at CDW-G** [seen]; S600 Rb $9.6–10.9k at CDW-G [F] | **S600/S650 $850–2,000 on eBay** [F] |
| **Meinberg LANTIME M1000/M1000S** (IMS) | PTP, NTP, SyncE and E1 can each be a reference via HPS100 modules. One timeReceiver per module, several modules possible. Selection is **MRS priority list + IRSA**, which holds the oscillator in preference to a worse reference [F] | OCXO-HQ: 1.5 µs at 6 h. **DHQ: 1.5 µs at 14 h, 5 µs at 25 h** [F]. Rb module HEM100 [F] | HPS100: 2048 clients per module; Default, Power, Telecom, SMPTE profiles [F] | not found (quote only) | **M1000 $2,500 on eBay.de** [?] |
| **Meinberg microSyncHR/RX** | "Two PTP-capable ports, timeTransmitter or timeReceiver" [F]. Selection by priority [F] | Per day: SQ ±220 µs, MQ ±65 µs, **HQ ±22 µs, DHQ ±4.5 µs** [DS 2020]. A newer snippet gives HQ as ±10 µs/day [F] | G.8265.1/8275.1/8275.2, Power, Enterprise [DS] | not found | not found |
| **Oscilloquartz OSA 5420 / 5421** | "Configurable to operate in Grandmaster, APTS, Boundary and Slave Clock modes", "APTS clock selection" [DS]. Number of PTP masters not stated | Quartz: 1.5 µs at 5 h. **HQ++ DOCXO or Rb: 1.5 µs at 2 d, 5 µs at 4 d** [DS] | 4 GbE, 512 clients, G.8265.1/8275.1/8275.2/Enterprise [DS] | not found | none found (eBay carries other OSA models) |
| **OSA 5430 / 5440** | "1588v2 PTP slave input (as backup to GNSS) - APTS". **"Up to 16 master/BC IP addresses"**, i.e. a G.8275.2 unicast master table, which is still BMCA-style [DS 5430] | OCXO / HQ+ / HQ++ DOCXO / Rb. 5430 hours not in the doc read (probably like the 5420) | up to 12 × 1/10G, 2048 clients [DS] | not found | not found |
| **OSA 5401 SyncPlug** (SFP) | GM/BC/slave/APTS, "PTP input to backup GNSS outage" [DS]. Effectively a single input | "high-stability OCXO", no holdover number in the doc [DS] | 64 unicast clients [DS] | not found | **$500 on eBay.de, used and tested** [?] |
| **OSA 5400 TimeCard** (PCIe) | GM/BC/slave/APTS [DS]. Number of inputs not stated | Quartz 1.5 µs at 5 h. HQ+ 13.5 h. HQ++ 18 h. **Rb 1.4 d** [DS] | the card's own ports | not found | not found |
| **Safran SecureSync 2400** | Ports "can be configured as master/server or as slave/client" [DS]. Reference selection by priority table (not verified) [F]. Option cards also support White Rabbit | Holdover after 4 h / 24 h: TCXO 12/450 µs, MSO 4/87, OCXO 1/25, HSO 0.8/8, LPN-OCXO 0.5/10, **Rb 0.2/1 µs** [DS] | Up to 12×1G and 8×10G. G.8275.2 is **master only**; Default, Power, Enterprise, 802.1AS [DS] | not found | SecureSync **1200** (older): $500–750 [F] |
| **Timebeat Open Time Server / Open TimeCard** | **"Clock Ensemble": "fuses GNSS, upstream PTP feeds, PPS ... weighted averaging with automatic outlier rejection"**, with weights from each input's own ADEV [F: timebeat.app] | OCXO ±1.5 µs per 24 h; SA-53 ~0.5 µs; SA-55 ~0.2 µs per 24 h [F] | G.8275.1/8275.2/ST2059/Default (linuxptp) [F] | **Server from £2,996 (Compact)**; Open TimeCard £6,634; OCP-TAP card from £2,750 (OCXO) [F] | n/a |
| **Protempis (Trimble) Thunderbolt GM200** | "Inputs: GNSS, 1588-PTP and SyncE" [DS]. Single input; selection not stated | OCXO **±1.5 µs over 4 h** (constant temperature, after 7 days locked) [DS] | G.8265.1/8275.1/8275.2/Enterprise/Power/SMPTE [DS] | **$2,555** (stepglobal, PTP+NTP) [F] | not found |
| **VIAVI (Qulsar) Qg 2** | "utilizes PTP and Synchronous Ethernet as input references", dual GbE, holdover "using a combination of PTP (in BC Mode), syncE or local oscillator" [DS] | **OCXO: 1.5 µs at 4 h. Super OCXO: 1.5 µs at 8 h** [DS] | 450 clients, G.8265.1/8275.1/8275.2 [DS] | not found | not found |
| **FibroLAN Falcon-RX** | Every port does PTP, so it can be a T-BC [DS] | "Stratum 3/3E" plus an optional pluggable Rb. **No holdover spec stated** [DS] | 20 ports, 256 clients [DS] | not found | not found |
| **Cisco NCS 540 / ASR 920** | T-BC with G.8273.2 Class C [F]. BMCA | **No holdover spec found** | yes | n/a | NCS 540 plentiful used [?] |
| **EndRun Meridian II / Sonoma** | GNSS references. **No PTP input found** [?] | US-Rb <1.1 µs over 1 day (≤5 °C delta, 7.5 °C/h, after 72 h locked) [DS: OscOptions.pdf] | Sonoma: PTP on 1–2 ports [F] | not found | not found |
| **Seiko TS-2950** | "time/frequency sources selectable" [F] | not found | GM | not found | not found |
| Safran WR-LEN / WR-Z16 | White Rabbit nodes (the gen-2 path). Sub-ns, >80 km [F]. **No holdover oscillator spec** | none | WR | quote | — |
| Tekron, Arista | not reached | | | | |

## Notes

1. **Only two candidates claim cross-input voting or combining.**
   - **TP4100/TP4500**: up to 3 PTP inputs with an "IEEE 1588-2019 majority vote" [DS]. The press release says "up to three connections to other grandmasters … majority vote mechanism to select the best input for APTS backup protection" [F].
     - This is a **selection** among the inputs, not a weighted merge.
     - It is framed as **APTS**, i.e. backup to GNSS. Our indoor box has **no GNSS at all**. Whether the vote still runs when PTP is the *only* reference (T-BC/T-TSC mode, no antenna) is the most important open question.
   - **Timebeat Clock Ensemble**: a real weighted merge with outlier rejection, but the outlier test is self-referenced: "more than N standard deviations from **its own** recent behaviour".
     - That rejects spikes.
     - It does not, on its face, reject a **steady** falseticker, i.e. a rooftop clock that is smoothly but wrongly offset. Ask whether the ensemble also cross-compares inputs.
   - Everything else is BMCA, a priority list, or (Meinberg) priority plus IRSA. Meinberg's IRSA is a sensible "trust the oscillator over a worse reference" rule, but it is not falseticker rejection.

2. **Holdover classes, normalized to time error at about 1.5 µs (typical, constant temperature, after long GNSS lock):**

   | hours to ~1.5 µs | units |
   |---|---|
   | ~4–6 h | GM200, Qg 2 OCXO, OSA 5420 quartz, Meinberg HQ |
   | 8–18 h | Qg 2 super OCXO, Meinberg DHQ 14 h, TP4100 OCXO 16.5 h, OSA 5400 HQ++ 18 h |
   | ~2 days | TP4100 super OCXO 52 h; OSA 5420 HQ++ or Rb, 2 days |
   | ~4 days | TP4100 Rb 4.3 days |

   SecureSync's figures are maximum (not typical) time error and give Rb **1 µs at 24 h** and HSO 8 µs at 24 h.

   All of these assume a stable temperature. OSA notes that HQ++ beats Rb when temperature varies. A datacenter is about the best case for that.

3. **Measured against our gen-1 20 ns target** [D]: none of these holds 20 ns for long. Scaling the vendors' own
   "hours to 200 ns" figures down by √10, which assumes the error grows quadratically (frequency drift dominant):
   - TP4100 OCXO, 4 h to 200 ns → ~1.3 h to 20 ns;
   - TP4100 super OCXO, 11 h → ~3.5 h;
   - TP4100 Rb, 1 day → ~7.6 h;
   - OSA 5400 Rb, 6 h → ~1.9 h.

   If the starting frequency error dominates instead, growth is linear and 20 ns comes 10× sooner. So the holdover
   clock buys **graceful degradation, from tens of ns to µs**, not continued spec compliance. "Hours to 200 ns" is the
   column to compare, and Microchip is the only vendor here that publishes it for every oscillator option:

   | unit | hours to 200 ns |
   |---|---|
   | TP4100 OCXO | 4 h |
   | TP4100 super OCXO | 11 h |
   | TP4100 Rb | 1 d |
   | OSA 5400 Rb | 6 h |

4. **Do-it-yourself route** (inferred, open source, and our own stack). A Linux host gets several timeReceiver ports (i210/i226), running one `ptp4l` per port. Selection with falseticker rejection comes from chrony (PHC refclocks, with selection and clustering) or from Timebeat's agent. Frequency comes from an OCP Time Card (OCXO, SA-53 or SA-55), and the host serves PTP out from another port.
   - chrony disciplines CLOCK_REALTIME, so getting it onto a serving PHC needs `phc2sys`, which adds ns-scale noise.
   - This fits bbgld's architecture (`docs/design/bbgld-process-architecture.md`). It is also the only option where the combining logic is ours to inspect.

5. **Bargain angle.**
   - Used SyncServer S600/S650 at $850–2,000 has the Rb option (<1 µs over 24 h) and a PTP-input licence, but the licence may not travel with the unit, it probably takes a single input, and it selects by priority.
   - Used Meinberg M1000 at about $2.5k could take two HPS100 timeReceivers with MRS priority.
   - Used TP5000: no confirmed PTP input, so it fails (a).
   - Used SecureSync 1200 at $500–750: the Rb variant exists, but PTP slave capability on that generation is unverified.
   - No used TP4100, OSA 5420 or Qg 2 listings were found.

## Ranked shortlist

**Best fit for (a)+(b)+(c):**
1. **TimeProvider 4100 with super OCXO or Rb.** It is the only box with a datasheet-stated multi-PTP-input vote, it has the best published holdover, and it is a full GM/BC with 8 ports. Price is quote-only.
2. **Timebeat Open Time Server (or Open TimeCard in our own host) with SA-53/55.** It is a genuine ensemble, open source, and a published £3–8.5k. It needs checking on steady-falseticker rejection and on how many timeReceiver ports it has.
3. **OSA 5420/5421 HQ++** (or a 5430). It has strong holdover (1.5 µs at 2 days) and slave/APTS modes, but the selection logic isn't documented.
4. **Meinberg M1000S with DHQ and 2× HPS100.** Priority plus IRSA, not voting, but a mature design.

**Best bargain:** a used **SyncServer S650 with Rb** ($850–2k) if the PTP-input licence is present, because it meets (b)+(c) and half of (a). Otherwise a used **Meinberg M1000** at about $2.5k. A **GM200** at $2.6k new is cheap, but it has a single input and only 4 h to 1.5 µs.

## Open questions

1. TP4100: does the 3-input majority vote run with **no GNSS antenna**, as a pure PTP-referenced T-BC/T-TSC? Do the inputs have to be in different domains or on different ports? What does "majority" do when there are only 2 inputs?
2. Timebeat ensemble: does it cross-compare inputs (catching a steady offset), or only test each against itself? How many PTP timeReceiver ports does the Compact tier have? What is the licence cost of the agent?
3. SyncServer S650: how many PTP input ports does the licence allow? Is it transferable on a used unit? What is the OCXO holdover figure?
4. Meinberg: does the HQ figure of ±22 or ±10 µs/day depend on the datasheet revision? What are the M1000S prices and the number of HPS100 slots?
5. OSA 5420/5430: what is the "APTS clock selection" algorithm, and how many simultaneous PTP masters can it take?
6. None of the specs cover **link asymmetry between rooftop and indoor**. Only Microchip ("enhanced automatic asymmetry compensation") and OSA ("automatic asymmetric delay compensation") claim anything, and that needs a GNSS reference to learn.
7. Every price marked [?] should be confirmed by opening the listing in a browser; eBay blocked automated fetches.

## Sources
- TP4100 sell sheet (mirror): https://ww1.microchip.com/downloads/aemDocuments/documents/FTD/ProductDocuments/Brochures/TimeProvider-4100-Series-Release-2.3-Sell-Sheet-00004146.pdf
- TP4500 v1.0: https://milexia.com/products/wp-content/uploads/sites/7/2024/02/TimeProvider-4500-Series-Release-1.0-00005123.pdf
- TP4100 v2.3 press release: https://www.microchip.com/en-us/about/news-releases/products/protect-critical-infrastructure-networks-with-the-timeprovider-4
- TP5000 (JP): https://www.marubun.co.jp/wp-content/uploads/2024/08/A4-TimeProvider-5000.pdf · EOL: https://syncworks.com/legacy/timeprovider-5000-tp5000/
- TP5000 used: https://www.ebay.com/itm/357929919011 · https://spwindustrial.com/1pc-used-microsemi-timeprovider5000-tp5000-with-warranty/ · https://www.ebay.com/itm/115769001097
- S650 at CDW-G: https://cdwg.com/product/microchip-syncserver-s650-network-time-server/5748370 · S600 Rb: https://cdwg.com/product/microchip-syncserver-s600-network-time-server-with-rubidium-atomic-osci/4354775 · S650 product page: https://www.microchip.com/en-us/products/clock-and-timing/systems/gnss-timing-instruments/syncserver-s650 · used: https://www.ebay.com/p/1787150918
- OSA 5420: https://navi.pl/wp-content/uploads/2016/04/1447064244-2015-11_DS_OSA5420_Series.pdf · OSA 5430: https://new-prod.telecomcauliffe.com/wp-content/uploads/2022/08/ADVA-OSCILLOQUARTZ-OSA5430.pdf · OSA 5400 TimeCard: https://www.shoshin.co.jp/c/oq/pdf/osa-5400-timecard.pdf · OSA 5401: https://austinsnerdythings.com/wp-content/uploads/2025/02/osa-5401-6.pdf · used 5401: https://www.ebay.de/itm/406367667000
- Meinberg microSyncHR DS: https://navi.pl/wp-content/uploads/2020/06/microsync_hr_meinberg.pdf · M1000S: https://www.meinbergglobal.com/english/archive/ims-lantime-m1000-s.htm · MRS/IRSA: https://www.meinbergglobal.com/download/docs/datasheets/english/ds_m600_mrs_2tsu.pdf · used M1000: https://www.ebay.de/itm/146465478593
- SecureSync 2400 DS: https://library.safran-navigation-timing.com/download/assets/SAFRAN_SecureSync+2400_Datasheet_08-12-2025_US.pdf/57165b8e251c11edb4ee7a6362dc0d68 · SS1200 used: https://www.ebay.com/itm/156701891663 · https://store.flagshiptech.com/spectracom-securesync-1200-0007-0601-1200-time-and-frequency-platform
- Timebeat: https://timebeat.app/hardware/open-time-server · https://store.timebeat.app/products/open-timecard · https://timebeat.app/learn/clock-ensemble-multi-source-fusion · https://store.timebeat.app/products/ocp-tap-timecard
- GM200 DS: https://eshop.sectron.eu/UserFiles/Image/TRIMBLE%20Thunderbolt%20GM200_Datasheet.pdf · price: https://shop.stepglobal.com/111224_dash_10/Thunderbolt-PTP-GM200-Grand-Master-%28PTP-%2B-NTP%29/pd.php
- Qg 2: https://www.viavisolutions.com/en-uk/literature/qg-2-multi-sync-gateway-and-ptp-grandmaster-brochures-en.pdf
- Falcon-RX: https://fibrolan.com/files/files_data/items/source/Falcon_RX_DS_2024_09_01_v2_4.pdf
- EndRun oscillators: https://endruntechnologies.com/pdf/OscOptions.pdf
- WR-LEN: https://safran-navigation-timing.com/product/white-rabbit-len
