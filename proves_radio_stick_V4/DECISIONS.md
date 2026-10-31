# Design decisions log (radio stick V4, LR2021 + 30 dBm front end)

V4 starts from V3 at 819b4ae. V3's decisions (`../proves_radio_stick_V3/DECISIONS.md`) still hold for the
MCU island unless a row below changes them. Rows marked **CALL** were made while Michael was away, using
the default named in the row; each is listed in the design-state artifact for his ruling.

| # | Decision | Why | Source |
|---|---|---|---|
| 1 | Replace the E22-400M30S with a native Semtech LR2021 and a discrete 1 W chain on the stick in rev 1 (no module, no barefoot rev) | Michael, 10-30 20:11Z | in-house radio thread |
| 2 | Front end follows the OreSat C3 UHF topology: gain-block PA, pads between stages, QPC1022 T/R switch, LPF, TX time-out, RF probe pads, coupler + two log detectors, SAW + LNA | Michael, 10-30 20:36Z | in-house radio thread |
| 3 | **CALL** OreSat C3 is used as a reference only: own schematic and generator, no OreSat files copied, so the stick keeps its license. The QPC1022 land pattern was drawn from the package size with OreSat's pad grid as a cross-check | OreSat is CERN-OHL-S; Michael has not ruled | coordinator brief |
| 4 | PA = Qorvo TQP7M9106 (2 W HBT, 50-1500 MHz, 5 V, QFN-24 4x4) | OreSat's TQP7M9105 is EOL; TQP7M9103/RFPA0133/TQP9309 EOL; TQP7M9104/QPA9442 start at 600 MHz; GRF5115 abs max 5.5 V too close to VBUS | research/rf-parts.md s2 |
| 5 | LR2021 TX (RFO_LF) and RX (RFI_LF) run as two separate 50-ohm ports; only one T/R switch, at the antenna side | LR2021 has separate PA and LNA pins; OreSat's AT86RF215 needed a second switch | Semtech AN1200.66 via research |
| 6 | Chain order TX: LR2021 match -> 6 dB pad -> PA -> coupler -> QPC1022 -> LPF -> J2. RX: QPC1022 -> SAW -> LNA -> (spare SAW) -> RX match | Coupler on the PA side keeps its loss out of RX; LPF last filters PA and switch harmonics | design |
| 7 | **CALL** SAW before the LNA (Q6 default) | ground stick sits near other transmitters; costs ~1.4 dB NF | grill round 1 |
| 8 | **CALL** Drive pad fitted at 6 dB, not OreSat's 10 dB | at ~17 dB PA gain (guess at 437 MHz) a 10 dB pad needs the LR2021 above its +22 dBm max | research s2.4 |
| 9 | **CALL** Hardware TX time-out ~10 s (R539 1M x C551 10 uF, threshold 64 %), auto re-arms when the radio leaves TX; no MCU clear line | Q5 default; simpler than OreSat's MAX941 latch + clear | grill round 1 |
| 10 | PA_EN = RF1_TX_EN (MCU) AND RF_LR_TX (LR2021 DIO8 RF-switch output) AND RF_TOT_OK; PA_EN drives the PA supply switch, T/R CTRL and both detectors | a stuck MCU line alone cannot key the PA; switch falls back to RX | design |
| 11 | RF1_RX_EN removed (PA3 now NC, R11 deleted); the LNA shutdown comes from LR2021 DIO7 (RF-switch output, low only in rx_lf), R532 pull-up holds it off at POR | hardware-timed LNA switching; frees an MCU pin | design |
| 12 | LR2021 VBAT from +3V3 (always on); PA and LNA from RF_VCC (U19 still gates it with RF_PWR_EN) | keeps SPI lines from back-powering an unpowered radio; PA needs 5 V | design |
| 13 | **CALL** 32 MHz TCXO (YXC OW7EL89CENUXK7YLC-32M, +/-0.5 ppm, JLC stock) instead of the EVK crystal | 1.5 W of PA heat on a small board; narrow LoRa BW at 437 MHz | design |
| 14 | **CALL** Thermal-via exposed-pad footprints on U501 (LR2021), U502 (PA), U508 (LNA) | 1.5 W PA dissipation and RF ground; the "no via-in-pad" default is about small SMD pads, but this is Michael's call | preferences default table |
| 15 | **CALL** Separate A2 RF sheet (`rf.kicad_sch`) instead of one flat A3 sheet; global labels only, no sheet pins | ~110 new parts do not fit beside V3's A3 content | preferences (small boards flat) |
| 16 | **CALL** LR2021 2.4 GHz port fitted as an experiment: Semtech EVK HF network + J501 u.FL, ~+12 dBm, no PA/LNA | Michael asked for the tradeoff; it costs ~47 mm² and ~14 parts on a board that grows anyway, and lets firmware exercise 2.4 GHz LoRa/FLRC before a DxWiFi-style chain; all parts can be left unfitted | Michael 01:54Z + layout review LS-07 |
| 17 | Match values (LR2021 TX/RX, PA input/output) are starting values scaled from vendor boards; they must be replaced by Semtech's 490 MHz values / Qorvo's 450-800 MHz design or an S-parameter sim before order | no 437 MHz reference reachable from the cloud | research s11 |
| 18 | Fallbacks on the board: PA bypass by coax pigtail TP501 -> TP503 (no bypass trace, see row 31), FL502 spare SAW footprint (R533 0R fitted), R534-R536 optional RX pad, DNP shunt-C tuning spots, six RF probe pads with a GND pad each (row 32). The R530 LNA bypass is deleted (layout review LR-16) | Michael's layout fallbacks | in-house radio thread |
| 19 | LCSC fields filled only where the number was confirmed (V3 BOM or research); the supply-chain pass fills the rest | never guess an LCSC number | preferences |
| 20 | EE r1 EE-01: PA supply switch U503 now on PA_PWR_EN = RF1_TX_EN AND RF_TOT_OK (new U511 74LVC1G08); DIO8 gates only the T/R switch and detectors; timer runs from RF1_TX_EN | the PA was only powered after the LR2021 had started TX | review-sch-ee-r1 |
| 21 | EE-02: R544 1M hysteresis on U510; R540 100R -> 10k; C551 to 0805 | chatter at the trip point; 26 mA discharge into a GPIO | review-sch-ee-r1 |
| 22 | EE-03: RT501 10k NTC at the PA pad + R545 -> PA_TEMP on PA3 (ADC1_IN8); firmware duty budget; note corrected to 2.3-3 W | the 10 s time-out alone is no duty limit | review-sch-ee-r1 |
| 23 | EE-04: 10 dB RX pad fitted after the LNA (R534/R536 95.3, was 96.3 before the supply pass; R535 71.5); LNA on +3V3 | a nearby 30 dBm stick drives the LR2021 input past +10 dBm abs max; ~1 dB NF cost | review-sch-ee-r1 |
| 24 | EE-05: LR2021 beads changed to 50 ohm @100 MHz (EVK BLM03EB500SN1D class), MPN left to the supply pass | 600 ohm 200 mA beads differ from the EVK | review-sch-ee-r1 |
| 25 | EE-06: drive pad default 3 dB (294/17.8/294); PA bypass lifts C517 and C526 | margin if PA gain at 437 MHz is <= 15 dB | review-sch-ee-r1 |
| 26 | EE-09: TP507 PA_VCC and TP508 PA_EN added; TOT_RC and LNA_SD left without pads (probe the resistors) | rails and enables only, per house rule | review-sch-ee-r1 |
| 27 | EE-07 firmware (LR2021 driver, DIO RF-switch config after every cold start) and EE-08 (1.5 A host, inherited) are carried to the bring-up list, no hardware change | not schematic items | review-sch-ee-r1 |
| 28 | **CALL** Board grows from 80.5 mm to 94.5 mm long; J2, H1, H3 and L2 move -13.90 mm in x; the MCU island stays where V3 put it | the RF loop needs ~1720 mm² at <= 40 % density; Michael allowed growth if layout is significantly better | layout review LS-02 |
| 29 | Layout review LS-01: QPC1022 RX on RF1 (pad 4), TX on RF2 (pad 8); Q501 2N7002 inverts PA_EN onto CTRL; R526 from +3V3 | the TX/RX loop cannot route on one layer with the switch pads as first assigned; fail-safe stays RX | review-sch-layout-r1 |
| 30 | C529 22 µF bulk on PA_VCC at the L507 cold end | 1 A PA bursts behind the TPS22918 | layout review D3 |
| 31 | R513 PA bypass deleted | a DNP 0R around a 17-20 dB stage leaves stubs and a feedback path; the pigtail does the same job | review-sch-layout-r1 LS-05 |
| 32 | Schematic r2: RF sheet redrawn on one A1 sheet to Greenberg's "Useful Schematics" rules; TP501-TP506 become 2-pole probe pads (`proves_rf:TestPoint_RF_1.0x1.0mm_GND`, GND pad 1.0 mm away); U501/U502/U508 carry the EP-via footprints in the schematic; LCSC Part fills from the supply pass. R511 17.8, R516/R518 61.9 and R522/R535 71.5 have no stocked part: consign or use the nearest stocked value | one sheet keeps every /RF/ net name the layout scripts use; probes need a ground next to the signal | supply pass, layout review |
