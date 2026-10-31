# Radio Stick V4: layout review, round 2 (principal RF/PCB layout)

**Scope.** `proves_radio_stick_V4.kicad_pcb` at `6a4dae9` (222 footprints, 38 on B.Cu, 2676 track segments, 747 vias). It is checked against round 1 (`reviews/review-layout-r1.md`, LR-01..LR-26), the pre-layout rules R1-R25 (`reviews/review-sch-layout-r1.md`) and DECISIONS rows 33-36. The repo was not edited. The JLC order-files commit `f243b3a` that follows `6a4dae9` is out of scope.

**Method.** Every number below comes from a script in `/home/claude/scratch/v4lr3/`. That folder holds the round-1 scripts, re-pointed at the new `board.json`, and these new ones:
- `census.py` (pcbnew): rules, via classes, vias in pads, B.Cu parts, refdes text.
- `in2.py`, `in2rast.py`, `in2png.py`, `broadside.py`: In2 plane slots, plane necks and B.Cu-over-In2 overlap.
- `pa2.py`: the via ring, the via row and C529.
- `edge.py`: edge stitching and copper-to-edge distance.
- `thermal3.py`: a 2-D finite-difference board model.

I ran DRC twice with `kicad-cli pcb drc --severity-all`: on the board as committed, and with `--refill-zones --schematic-parity` (`drc.json`, `drc_refill.json`). The round-1 board was re-measured with the same scripts (`geo_r1.py`, `in2_r1.py`) so that the two rounds can be compared.

**Rule source.** The only "Greenberg" material in the repo is the schematic style guide ("Useful Schematics", cited in `tools/gen_v4_schematic.py` and DECISIONS 32). It has no layout rules, so I applied R1-R25 again. The one place it reaches the board is that the probe-pad levels the schematic now carries need labelled pads on the silk (LR2-11).

## 1. Verdict

All five round-1 blockers are fixed and DRC is clean. The RF lines stay on F.Cu over an unbroken In1, with no In1 tracks and no vias on RF nets. **The board is still not ready to order: 4 items must be fixed first.**
- The In2 fallback routing runs SPI1_MOSI and the LR2021 IRQ line under the MCU crystals. It also cuts V3's In2 GND guard under them.
- The QPC1022 land pattern is still unverified.
- The fab requirements the layout depends on are not written down anywhere an order would pick them up: the 7628 stackup, ENIG and POFV.
- The QPC1022 paddle via uses JLC's 0.15 mm minimum-drill class when a standard 0.20 mm drill fits.

The PA thermal limit is now understood well enough to run an EM prototype under a firmware duty budget. One free board change would remove most of the problem (LR2-05).

**Counts: 0 blocker, 5 major, 10 minor. Must fix before ordering: LR2-01, LR2-02, LR2-03, LR2-04.** LR2-05 should be done before ordering because it costs nothing. Everything else is acceptable for an EM prototype.

## 2. Claim check

| Claim | Measured | Status |
|---|---|---|
| DRC: 0 errors, 0 unconnected | 0 / 0 on the board as committed **and** after a zone refill. No DRC exclusions. Warnings: 32 silk_over_copper, 26 silk_overlap, 3 starved_thermal (J5 only, down from 15), 199 library-path. Parity: 62 net_conflicts, all on no-connect pads; 168 missing `LCSC Part` fields on footprints (harmless while the BOM is built from the schematic); FID1-3 extra. | True |
| LR-01 SIMO caps grounded | C503 0.40 mm, C505 0.45 mm to a GND via. C504/C506 GND pads sit on a 4.67 mm² B.Cu island with 0 vias, joined by 0.30 x 1.17 mm B.Cu straps to the U501 B.Cu EP (25 vias), which puts the nearest via 1.39 mm away. `padfrag.py` flags only those two, and both are strapped. | True |
| LR-02..05 MISO, LNA_SD, SW_CTRL, Y501 | 0 unconnected. Y501 pad 2 GND via 0.39 mm. | True |
| LR-06 partial: pad 9 via-in-pad 0.25/0.15 | Present. The pin functions match the Qorvo datasheet pinout (1/3/9 GND, 2 ANT, 4 RF1, 5 CTRL, 6 EN, 7 VDD, 8 RF2). The geometry is still unverified: the mounting-pattern dimensions are not in the PDF text, and the EasyEDA/LCSC fetch is blocked by the proxy. | True; see LR2-02 and LR2-04 |
| LR-07 59/62 ≤ 0.5 mm, C522 0.89 | `capgnd.py`: 3 of 62 pads over 0.5 mm. C522 is 0.89; C504 and C506 are 1.39 through the strap. LPF shunts are at 0.25 mm. | True |
| LR-08: 66 % both sides, max pitch 2.67, HF2/HF3/LR_RFI/LR_RFO 0 %, left gap 9.4 | 66 % both sides and 89 % one side over 191.2 mm; NN max 2.67 (median 0.91), 234 fence vias. Also at 0 %: HF1, LR_RFI_HF, LR_RFO_HF, TXM1, PA_IN_PAD; CPL_FWD is at 7 %. Left gap 9.4 mm (r1: 7.5). **Not reported:** a 13.4 mm gap on the top edge at x 199.6-213 and no vias on the right edge. | True, understated |
| LR-09: 24 GND vias near the PA | 22 within 1.5 mm of the body edge (5 of them 0.3 mm drill), 34 within 3 mm, 59 within 5 mm. R14 (≥ 10) passes. The EP field is still 3 x 3 x 0.3 mm. F.Cu GND covers 50 % of the 10 x 10 mm square. | True |
| LR-10: 50 % windowpane | U501 4 x 1.3² = 6.76 / 13.69 mm² = 49 %. U502 4 x 0.95² = 3.61 / 7.29 mm² = 50 %. | True |
| LR-11: VDCC/VPAX on In2, 0.4 mm | LR_VPAX 24.7 → 11.7 mm, with vias down from 12 to 4. LR_VDCC 17.8 → 14.1 mm, 2 vias. LR_VDCC1 is also on In2 (2.1 mm, 0.2 mm wide). The LR_VDCC via at (202.32, 93.75) still cuts In1 under LR_RFO and L502. | True; see LR2-10 |
| LR-12: via row | 6 vias at x 188, y 85/86/88/89/90/92.15. Gaps are 2.0 mm (PA_VCC B.Cu crosses at y 87) and 2.15 mm, not 8 vias at 1 mm. C529 is now 0805 on B.Cu at (186.2, 86.05), pad 1 on the 1.0 mm PA_VCC run, GND via 0.30 mm. | Partial, acceptable |
| LR-13 not done | HF4 is 5.95 mm (32° at 2.44 GHz), unchanged. | True |
| Four signals on In2 | In2 carries **6 RF-side nets plus VBUS**: PA_TEMP 28.1 mm, RF1_IO2 27.9, RF_PWR_EN 24.6, SPI1_MOSI 14.1, LR_VDCC 11.9, LR_VPAX 7.9, LR_VDCC1 2.1, and VBUS 9.4 (from V3). RF1_IO2 and SPI1_MOSI run under Y101/Y102. | Understated; see LR2-01 |
| PA Tj 151-181 °C at 2.3 W | My 2-D model gives 146-168 °C in open air and 185-194 °C in a closed case (θjc 22 K/W assumed). | Believable (§4) |

## 3. New-risk checks

**In2 routing.**
- In1 is still the RF reference: it has no tracks, and it covers 91 % of the LR2021 window (5 x 5 mm + 1 mm), 88 % of the TCXO and 85 % of the XTA route. The gaps are via antipads.
- In2 tracks cross under RF lines for only 0.5-0.9 mm each, all with In1 between: LR_VDCC under LR_RFI/LR_RFO/LR_RFI_HF, PA_TEMP under LR_RFO_HF/HF4/LR_RX_IN.
- In2 copper under the LR2021 window fell from 63 % to 47 %, and under the TCXO_OUT/XTA route from 83 % to 46 %.
- B.Cu signals that use In2 as their reference now cross slots cut by In2 tracks (`in2rast.py`): SPI1_MISO 12.3 mm, LNA_SD 8.9, SPI1_SCK 4.2, SPI1_CS0 4.2, LR_VR_PA 3.8, RF_LR_TX 2.4, RF1_RST 2.3, OSC_OUT 1.8, OSC32_IN 1.7, OSC32_OUT 1.4. On the r1 board the same check finds none.
- Broadside overlap, with B.Cu 0.21 mm from In2: SPI1_MISO over RF_PWR_EN 5.1 mm, over SPI1_MOSI 3.4 mm and over RF1_IO2 1.8 mm; OSC32_IN/OUT over RF1_IO2 1.6 mm and over SPI1_MOSI 1.1 mm.

**+3V3 plane.**
- The area fell from 2408 to 2204 mm², mainly because the via count rose from 460 to 747. The In2 antipad is 0.96 mm against a median fence pitch of 0.91 mm.
- After a 0.3 mm erosion, the TOT-logic region (x 165-186, y 110-117; U509-U511) separates as a 45 mm² piece, so it hangs on necks under 0.6 mm wide. Its loads draw a few mA, so this is minor.

**Via-in-pad.**
- 87 vias touch SMD pads, and 40 of them have the hole inside the pad. On top of those come the 25 + 9 + 2 EP-field vias and the U507 paddle via.
- All 747 board vias are tented, and the board setup has filling = no and capping = no. Without POFV, every one of those vias wicks.
- The custom DRC rules are scoped to `A.Parent == 'U507'` and relax nothing elsewhere.

**C504/C506 strap and C529.** Both are sound (§2).

**ESD and USB.**
- The antenna has an ESD shunt: L2 120 nH on RF_ANT, 5.2 mm from the J2 centre pin.
- USBLC6 U4 is in the V3 position. Its GND via is 1.81 mm away (minor). D+ and D- are 21.6 / 15.5 mm, a skew that is harmless at Full Speed.

**SMA launch.** J2 is a vertical THT part. The 0.36 mm line steps onto the 2.05 mm centre pad, which is negligible at 437 MHz. The GND legs are 0.53 mm from the edge, and the only In1 miss is the centre-pin antipad.

**JLC capability.**
- 589 vias are 0.46/0.2 and 158 are 0.56-0.6/0.3, which is the standard class.
- The one 0.25/0.15 via (U507) is JLC's 4-layer absolute minimum, and its annular ring of 0.05 mm is also the minimum.
- JLC's own via-in-pad guide asks for a pad of at least 0.35 mm on filled vias.
- JLC makes POFV free only on 6-20 layer boards; on 4-layer it is a paid option, to be confirmed at quote.

## 4. PA thermal (`thermal3.py`)

The model treats the board as a single copper sheet: 1 oz outer layers, 0.5 oz inner layers, 60 % F.Cu. It applies h on both faces and puts the source at the U502 EP. The total is θjc + R_local (EP to vias to planes, 4-8 K/W) + the sheet rise at the EP.

| Case (2.3 W, Ta 25 °C) | Sheet R at EP | Tj, θjc 13 | Tj, θjc 22 |
|---|---|---|---|
| Still air, h 10 | 32.4 K/W | 139-148 °C | 159-168 °C |
| Air plus radiation, h 15 | 26.5 | 125-134 | 146-155 |
| Closed plastic case, h 6 | 43.6 | 164-174 | 185-194 |
| 1 oz inner layers (JLC option), h 10 | 27.8 | 128-137 | 149-158 |
| **8 x 8 mm B.Mask window + stick-on 14x14x6 Al sink** | 19.4 | 109-118 | **130-139** |
| B.Mask window + 1 mm gap pad to an Al enclosure | 13.1 | 94-103 | 115-124 |

- θjc is the ambiguous 22 K/W from `research/rf-parts.md`, and the Tj abs max is 170 °C.
- The EP vias are a small term. Most heat leaves through In1, 0.21 mm down: 9 × 0.3 mm vias to In1 come to 3.0 K/W, and through the full board depth to 23 K/W. Going from 3 x 3 to 4 x 4 × 0.25 mm saves only 2-4 K.
- **Cheapest improvement.** Open B.Mask over 8 x 8 mm under U502. The B.Cu there is already 100 % GND, with no parts and no tracks (the rule area holds). Then fit a stick-on heatsink or a gap pad. That saves **29 K** with the heatsink or **44 K** with the enclosure pad, at no board cost.
- **Duty cycle.** The board time constant is about 3 min (C ≈ 11 J/K). For bursts of ≥ 10 s inside periods much shorter than that, Tj ≈ Ta + P·R_fast + D·P·R_board. R_fast is about 46 K/W with θjc 22 and about 33 K/W with θjc 13.
  - Tj ≤ 150 °C needs **D ≤ 50 % in still open air**, **D ≤ 29 % in a closed case**, D ≤ 80 % with radiation, and continuous operation with the heatsink window.
  - If θjc really is 13 K/W, continuous operation in open air reaches 139-148 °C.
  - The 2.3 W is the PA quiescent current at 5 V, so "duty" means the time PA_PWR_EN is on, not the time spent transmitting.

## 5. Findings

| ID | Sev | Order? | Finding | Measured evidence | Concrete fix |
|---|---|---|---|---|---|
| LR2-01 | **major** | **MUST** | In2 fallback routes run under the MCU crystals and cut V3's In2 GND guard. This is a regression from r1. | RF1_IO2 (LR2021 DIO2 → EXTI5) runs on In2 (214.2, 92.5) → (216.6, 94.9) → (216.6, 96.5), through the **Y102 (32.768 kHz) centre**, then diagonally under **Y101 (16 MHz)**. SPI1_MOSI on In2 runs (214.2, 94.6) → (216.3, 96.7) → (216.8, 98.3) under both crystals. The In2 GND island shrank from 38.2 to 17.2 mm², and Y101 and Y102 pads are no longer over In2 GND (they were all over it in r1). B.Cu OSC32_IN/OUT sit broadside over RF1_IO2 for 1.6 mm and over MOSI for 1.1 mm, at 0.21 mm separation. | Rip up RF1_IO2 and SPI1_MOSI, and route them on F/B or on In2 outside x 214-219.5 / y 92-102.5. Restore the In2 GND island to its r1 outline (x 215.0-220.3, y 93.3-101.0). Add an In2 track keep-out rule area over the Y101/Y102 courtyards + 1 mm, so the maze cannot fall back into it again. Put SPI1_* first in `FIRST`. |
| LR2-02 | **major** | **MUST** | The QPC1022 land is unverified (DECISIONS 34). A wrong grid puts 30 dBm on the wrong pads. | Footprint: 0.2 mm pads on a 0.4 mm grid, 0.2 x 0.6 mm paddle; descr says "UNVERIFIED". The pin functions match the datasheet. The dimensions are not in the PDF text, and the cloud fetch of the drawing and of LCSC C22405219 was refused. | A human opens the Qorvo PDF (the "PCB Mounting Pattern" page) or the LCSC/EasyEDA footprint of C22405219 and checks pad size, pitch, paddle size and pin-1 orientation against `make_qpc1022_footprint.py`. Record the result in DECISIONS. |
| LR2-03 | **major** | **MUST** | The fab requirements the layout depends on are not in any order document. | Z0 50.4 Ω needs the 0.2104 mm prepreg of JLC04161H-7628; on a 0.0994 mm (3313) prepreg the same 0.36 mm line is **30.9 Ω**. The `.kicad_pcb` has copper_finish "None", via filling and capping "no", and In1 at 15.2 µm but In2 at 35 µm. Via-in-pad depends on POFV: 40 holes in pads, 47 rings touching pads, 37 EP and paddle vias. 0.2 mm LGA pads need ENIG. | Write the order spec into `jlcpcb/README` and DECISIONS: 4-layer JLC04161H-7628, ENIG, "via-in-pad epoxy filled + capped", 1 oz outer (0.5 oz inner, or 1 oz if bought for thermal). Set filling and capping on the in-pad vias in the board file, and fix the In2 thickness. If POFV is not offered on 4-layer, either go 6-layer (free POFV) or move the 87 vias ≥ 0.35 mm off their pads. |
| LR2-04 | minor | **MUST (cheap)** | The U507 paddle via is in JLC's minimum class, below JLC's via-in-pad recommendation. | 0.25/0.15 mm via with a 0.05 mm ring. JLC asks for a pad ≥ 0.35 mm on filled via-in-pad. It is the only 0.15 mm hole on the board. | Use a 0.30/0.20 via. Its copper is 0.15 mm from pads 2 and 6 (board minimum 0.127) and its hole is 0.20 mm from them. Change the `v4_rules.py` rule to hole 0.20 / hole_clearance 0.19. |
| LR2-05 | **major** | should (free) | PA Tj exceeds 150 °C continuous, and a closed case exceeds the 170 °C abs max. | §4: 159-168 °C in still air and 185-194 °C in a case, at 2.3 W with θjc 22. The author's 151-181 °C is consistent with this. | Open an 8 x 8 mm B.Mask window under U502 (x 184-192, y 90.75-98.75), inside the existing B.Cu rule area; that is −29 / −44 K. Firmware: PA_PWR_EN duty ≤ 50 % in open air or ≤ 25 % in a case, over any 3-min window. Optionally buy 1 oz inner layers (−10 K). EM: acceptable with the duty budget. |
| LR2-06 | **major** | EM ok | In2 signal routing slots the +3V3 reference of B.Cu digital lines under the LR2021/TCXO and couples nets broadside. | §3: In2 under the LR2021 at 47 % (r1 63 %) and under XTA/TCXO_OUT at 46 % (r1 83 %). SPI1_MISO crosses slots for 12.3 mm, SCK and CS0 4.2 mm each. MISO is broadside over MOSI for 3.4 mm, over RF_PWR_EN 5.1 mm and over RF1_IO2 1.8 mm. In1 under the core stays at 85-91 %, so the RF lines are unaffected. | Keep only LR_VDCC, LR_VPAX, LR_VDCC1 and PA_TEMP on In2. Bring SPI1_MOSI, RF1_IO2 and RF_PWR_EN back to F/B with a rip-up pass. Where a B.Cu net must pass over an In2 track, cross at 90° and keep it ≥ 0.5 mm off any parallel run. |
| LR2-07 | minor | EM ok | The PA NTC sees under half of the junction rise. | RT501 at (184.6, 100.1) is 6.34 mm from the U502 centre. The model gives a 53 K rise at RT501, against 74 K at the EP sheet and a Tj rise of 114-143 K. | Firmware: Tj ≈ Ta + 2.2-2.7 × (T_ntc − Ta), so cut back at T_ntc ≈ 70 °C. Optionally move RT501 to within 1 mm of the body edge on EP-connected F.Cu (+8 K of signal). |
| LR2-08 | minor | EM ok | The +3V3 In2 plane is perforated by the new stitching. | 747 vias against 460. Plane 2408 → 2204 mm². After a 0.3 mm erosion, a 45 mm² region (U509-U511) separates. | Use an In2 clearance of 0.2 mm for GND vias (antipad 0.86 mm, below the 0.91 mm pitch), or drop alternate vias in double rows. |
| LR2-09 | minor | EM ok | The fence and edge stitching remain below the r1 gate. | 66 % both sides against the ≥ 80 % gate. Left edge gap 9.4 mm (y 107.8-117.2). Top RF gap 13.4 mm (x 199.6-213). Right edge 0 vias. At 437 MHz, λg/20 ≈ 19 mm, so this is fine electrically. | Add 3 left-edge vias (y 110, 112.5, 115) and 4 top-edge vias over x 202-212 where the pour allows. Fence HF1-HF4 only if the 2.4 GHz port is populated. |
| LR2-10 | minor | EM ok | In1 antipads beside RF lines (r1 LR-15) are not fixed, and a new one was added. | LR_VDCC via (202.32, 93.75), 0.34 mm from LR_RFO. +3V3 via (168.95, 95.25) by SW_TX. LNA_SD_R via (161.45, 106.15). **New:** LR_VR_PA via (203.45, 97.7) by LR_RFO_HF. | Move each via so that its In1 antipad clears the line edge by ≥ 0.8 mm. For VDCC, drop it beside C503 on the far side from LR_RFO. |
| LR2-11 | minor | EM ok | Silk is not usable for RF bring-up, and r1 LR-22 is not fixed. | 201 of 222 references are hidden, including every RF passive and TP501-TP508. The board has no block labels. The silk_over_copper / silk_overlap counts are 32 / 26, identical to r1. Visible references are 1.0 / 0.15 mm (JLC minimum line is 0.153 mm); U507 uses 0.8 / 0.12 mm. | Label TP501-TP508 and the blocks (PA, LNA, T/R, LPF, FWD, REV, TCXO) at 1.0 / 0.16 mm on F silk. Move the U501/U502/U504/U505/U509-U511/J501/FL502/Y501/D501 references off their pads. Export a bring-up PDF (F.Fab with all references) next to the schematic's probe-level notes. |
| LR2-12 | minor | EM ok | Copper reaches the edge at the minimum, and FID2 sits on the edge. | The zone fill is 0.20 mm from the edge on all four layers, including In1 GND and In2 +3V3. FID2's courtyard is 0.20 mm past the top edge at (191.0, 85.4). | Set the zone edge clearance to 0.3 mm (0.5 mm on inner layers). Move FID2 to y ≥ 86.3. |
| LR2-13 | minor | EM ok | The bottom side of the assembly has no fiducials. | 38 B.Cu parts, including C529 (0805 22 µF) and C503-C506. The heaviest is C4 (1210), then Y101 (3225) and U19 (SOT-23-6), so no glue is needed. 0 B.Cu fiducials. | Add 2 B.Cu fiducials at opposite corners. |
| LR2-14 | minor | EM ok | The USB ESD return is long (inherited from V3). | U4 GND pad is 1.81 mm from the nearest GND via. | Add a GND via ≤ 0.5 mm from U4 pin 2. |
| LR2-15 | minor | EM ok | Some r1 minors are still open. | LR-13: HF4 5.95 mm (port DNP per DECISIONS 16). LR-16: FL502 still at (178.5, 105.25), DNP, stubs about 2.8 mm. LR-17: L508/L509 still coaxial with a 1.52 mm gap. LR-19: no tuning ladder, only C527 DNP. LR-26: 7 F/B islands under 2.2 mm² at J5 and 6 single-via fragments. | Same fixes as r1. LR-19 is worth doing before the first match tune, at no cost. |

## 6. Must-fix before ordering

1. **LR2-01**: move RF1_IO2 and SPI1_MOSI out from under Y101/Y102, restore the In2 GND guard and add an In2 keep-out.
2. **LR2-02**: verify the QPC1022 land pattern against Qorvo's mounting pattern, or against the LCSC C22405219 footprint.
3. **LR2-03**: write the order spec down (JLC04161H-7628, ENIG, POFV) and set via filling and capping in the board.
4. **LR2-04**: change the U507 paddle via to 0.30/0.20.

Do LR2-05's B.Mask window in the same pass, because it is free. Then re-run `kicad-cli pcb drc --severity-all --refill-zones`, `padfrag.py`, `in2rast.py`, `broadside.py` and `edge.py`. The round-3 gate:
- DRC 0 / 0;
- no In2 track within 1 mm of the Y101/Y102 courtyards;
- In2 copper under the LR2021 window ≥ 60 %;
- the U507 via at 0.20 mm drill or larger;
- the order spec committed.
