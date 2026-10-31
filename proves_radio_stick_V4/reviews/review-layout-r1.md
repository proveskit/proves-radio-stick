# Radio Stick V4: first full layout review, round 1 (principal RF/PCB layout)

**Scope.** This review covers `proves_radio_stick_V4.kicad_pcb` at `e57dd33`: 94.5 x 32.94 mm, 220 footprints (183 on F.Cu, 37 on B.Cu), 2505 track segments and 460 vias. I checked it against the pre-layout spec (`reviews/review-sch-layout-r1.md`, rules R1-R25), `DECISIONS.md` and the layout author's list of known deviations. I did not edit the repo.

**Method.** Every number in this review comes from a script run on the board file. I did not estimate anything by looking at renders. The scripts are in `/home/claude/scratch/v4lr2/` and are plain python unless marked:
- `dump.py` (KiCad 10 pcbnew, run with `kc.sh`) writes `board.json`: pads, tracks, vias and the filled zone polygons.
- `geo.py` holds shared geometry and the Z0 models, which are the same as v4lr1 `z0.py`.
- `rfgeo.py` measures the pour gap, Z0 and In1 continuity under every RF segment. `voids.py` finds the In1 cuts. `fence.py` measures fence coverage. `bends.py` checks corners and neck-downs. `couple.py` measures spacing between RF groups.
- `ep.py`, `thermal2.py` and `paout.py` cover the PA. `core.py`, `capgnd.py` and `padfrag.py` cover the LR2021 core and the GND returns. `islands.py` finds pour islands. `mixed.py` covers digital copper near RF. `mfg.py` covers manufacturing.
- `probe.py` (an A* router on a 0.1 mm grid), `spot.py` and `bestspot.py` check whether the proposed fixes fit.
- I re-ran DRC with `kicad-cli pcb drc --severity-all` and saved the result to `drc_r2.json`. It matches the author's `drc_final.json`: 1 error, 9 unconnected items, 73 non-library warnings and 199 library-path warnings.

**Rule source.** The brief says "defer to Greenberg's rules whenever possible". I found no "Greenberg" rule set in the repo, in `research/` or in the earlier reviews. I therefore applied R1-R25 from the pre-layout review. If a Greenberg document exists, it should be linked so that round 2 can be checked against it.

## 1. Verdict

The RF topology is right. The TX/RX loop has no crossings, every RF net stays on F.Cu with no vias, In1 is unbroken under every RF pad except one, and the PA output match spacing matches the design (C525 sits 10.2 mm along the line). **The board is not ready to order.** It has 5 blockers, and each one by itself makes the radio dead or unsafe:
- three of the five SIMO output capacitors have no ground;
- SPI MISO is open;
- the LNA enable is open;
- the T/R switch control is open;
- the TCXO ground is open.

Below those are 8 majors. Most come from the maze router and the GND stitching pass: shunt-cap GND vias are 1-5 mm from their pads, the via fence covers only 22 % of the RF length on both sides, there are almost no edge vias, and the PA thermal and paste details are weak.

**Counts: 5 blocker, 8 major, 13 minor.**

## 2. Measured RF line facts (item 1)

**Width and Z0.**
- Every RF line is 0.36 mm wide on F.Cu. The pour keep-back measured from the line edge has a median of 0.50-0.66 mm and a minimum of 0.50 mm on every net, which is the `.kicad_dru` rule.
- The line is therefore fenced microstrip. Hammerstad-Jensen with t = 35 µm gives **50.4 Ω** (εr 4.4) and 49.9 Ω (εr 4.5).
- Wadell's GCPW formula at a 0.5 mm gap with t = 0 gives 54.8 Ω. After the thickness correction (−3.1 Ω), that is **≈ 51.7 Ω**.
- On the 2.4 GHz nets and at the LR2021 pins the gap opens to 0.7-1.35 mm, which gives up to 57.6 Ω (t = 0) or about 54.5 Ω corrected.
- **The lines pass at 50-52 Ω.** Changing the netclass clearance to 0.2 mm has no effect on the lines, because the 0.5 mm pour rule governs.

**Neck-downs.**
- 0.16 mm × 0.5 mm into the QPC1022: 73 Ω for 0.5°.
- 0.20-0.25 mm × 0.25-0.65 mm at the QFN and DFN pins: 61-67 Ω.
- SAW_OUT and LNA_OUT_DC are 0.25 mm wide for 4.7-4.8 mm, but those are the R530 bypass branches (see LR-16).
- All of these are below 1° at 437 MHz, so they are electrically negligible.

**Reference plane (In1 GND).** I sampled at 0.1 mm along each line, at the centreline and at ±0.5 mm and ±0.8 mm, and checked every corner of every RF pad. In1 is continuous everywhere except at four antipads:
- the `LR_VDCC` via at (202.32, 93.75): 0.34 mm from the LR_RFO edge, and its antipad clips the L502 hot pad corner;
- the `+3V3` via at (168.95, 95.25), beside SW_TX;
- the `LNA_SD_R` via at (161.45, 106.15), beside LNA_RFOUT;
- the J2 centre-pin antipad, which is unavoidable.

There are no In1 tracks.

**Via fence** (`fence.py`). A sample counts as fenced when a GND via sits 0.4-1.6 mm to the side and within ±1 mm along the line, which is the R9 rule of ≤ 2 mm pitch.
- Over 200.8 mm of RF line, **56 % is fenced on at least one side and 22 % on both sides**.
- These nets have **0 %**: PA_RFIN, PA_IN_M, CPL_FWD, LNA_IN, LNA_RFOUT, LR_RFO, LR_RFI, LR_RFO_HF, LR_RFI_HF and HF2. HF3 has 7 %.
- The `rf_fence` group has 94 vias with a nearest-neighbour pitch of 1.42 mm (median) and up to 5.9 mm (maximum). Their distance from the line centre is 1.26-1.28 mm, which puts them 0.6 mm past the pour edge, inside the rule.

**Bends.**
- 32 corners are 45° mitres and 11 are straight. 13 corners are 90°.
- Of the 90° corners, 11 sit on or at a pad (T-junctions at L504, TP501, R511, the HF2/HF3 caps and the QFN bars).
- Two are open-line corners: SW_ANT at (168.0, 88.61) and SW_TX at (169.3, 94.5). At 437 MHz they do not matter.

**Segment lengths** (mm):

| Group | Net lengths (mm) |
|---|---|
| TX low | LR_RFO 2.98, TXM1-3 1.0 / 4.2 / 3.3, LR_TX_OUT 6.2, PA_IN_PAD 2.5, PA_IN_M 3.1, PA_RFIN 6.4 |
| TX high | PA_RFOUT 18.5, PA_OUT_M 6.5, SW_TX 4.2 |
| Antenna | SW_ANT 6.6, LPF_M 3.7, RF_ANT 8.3 |
| RX | SW_RX 7.9, SAW_OUT 6.1, LNA_IN 1.0, LNA_RFOUT 2.9, LNA_OUT_DC 24.7, RX_POST 6.5, LR_RX_IN 27.1, RXM1 4.3 |
| 2.4 GHz | HF1 1.0, HF2 3.1, HF3 4.6, HF4 6.0, RF_ANT_HF 5.1 |

**PA output** (`paout.py`).
- The path runs from the pin-15 tip, through the U-fold, to the C525 tee: 9.62 mm, plus a 0.62 mm stub, for **10.24 mm**. That meets R10 (10.0 ± 0.25 at the tee). It is 9.6° at λg = 376 mm.
- C526 sits at 14.7 mm.
- The L507 hot pad is 2.16 mm from the pin tip, through a 1.42 mm perpendicular stub. R11 asks for ≤ 1.5 mm, so this is marginal but acceptable.
- The cold-end order is correct: C524 100 p → C521 1 n → C522 100 n → C523 10 µ, with C529 22 µ beside them.

**Coupling and isolation** (`couple.py`, edge-to-edge).
- PA input to PA output: closest 3.60 mm, and only across U502's own pins. Measured between the networks (L506 to L507), the gap is 7.8 mm. R13 (≥ 5 mm) passes.
- TX-high to RX: 1.04 mm, only at the QPC1022 pads.
- ANT to TX and ANT to RX: 0.56 mm at the switch. That is inherent to the 1.1 x 1.5 mm part.
- Coupler and detector chains to ANT and RX: ≥ 2.6 mm, which passes R16.
- At the LR2021, RFO to RFI is 0.39 mm and RXM1 to TXM1 is 0.57 mm. That is EVK-like, because the pins are adjacent.
- LR_RFI_HF to LR_RFI is 0.28 mm.

**LPF.** L508 and L509 are both at rot 180 and collinear, which puts their winding axes coaxial. Their pad gap is 1.52 mm, so R18 (≥ 1.5 mm) passes only at the limit. The LPF output is about 18 mm from the PA output network, which passes the ≥ 15 mm rule.

**Coupler to detectors.**
- FWD: pin 6 → R517 → C530 → U505 is about 7.5 mm of line. U505 is 8.1 mm from U504.
- REV: about 9.3 mm of line. U506 is 8.6 mm from U504.
- R16 (≤ 10 mm) passes.
- The first pad resistors are 1.81-1.89 mm from pins 6 and 3, against a rule of ≤ 1.5 mm.
- Detectors to the PA: 17.4 and 14.3 mm (≥ 12 mm). LNA to the PA: 27.7 mm. TCXO to the PA: 22.0 mm (≥ 20 mm). All pass.

## 3. PA (item 2)

**Footprint and via field.**
- The footprint is `QFN-24…Vias3x3_0.3`: 9 vias of 0.56/0.3 at a 1.0 mm pitch, open on top inside the EP mask opening and tented on B.Cu.
- The paste is 4 apertures of 0.46 mm, which is **12 %** of the 2.7 mm EP.
- Pins 3, 6, 13 and 17 are GND and are tied to the EP with 0.25 mm F.Cu stubs. That is fine.

**Ground copper around the PA.**
- In the 10 x 10 mm square, In1, In2 (the GND island) and B.Cu are 100 % GND. F.Cu GND covers only **48 %**.
- B.Cu has no parts and no tracks in the square (the keep-out works).
- There are only **2 GND vias within 1.5 mm of the body** (R14 asks for ≥ 10), 5 within 3 mm and 12 within 5 mm.
- Only 2 GND vias (189.6, 90.3) and (187.1, 90.3) separate the input column (C517/L506/TP502 at x 190-194) from the output column (L507 and the PA_VCC caps at x 184). C529 22 µF at (187.9, 85.7) sits between the two columns.

**PA_VCC.**
- 39.1 mm of 1.0 mm B.Cu, with 2 vias of 0.6/0.3 at each end, then 0.8 mm F.Cu (8.6 mm) to the cold end. That is about 19 mΩ of copper, which is fine at 1 A.
- The run is referenced to the In2 **+3V3** plane, not to GND, so its transient image current flows on +3V3. U503's slew control keeps the edge in the hundreds of µs, so this is minor (LR-25).

**Junction rise** (`thermal2.py`, the same 1-D method as `thermal.py`):

| Element | Value |
|---|---|
| θjc (memory, ambiguous) | 22 K/W |
| Via field, 9 × 0.3 mm | 18.1 K/W |
| Spreading in B.Cu ∥ the In2 island (r 1.35 → 8 mm) | 10.5 K/W |
| Board to air (h = 10 W/m²K, both faces) | 16 K/W |

- At 2.3 W the rise is **141-172 K**, so Tj is 166-197 °C at 25 °C ambient.
- At 3 W the rise is 184-224 K.
- The fast terms (θjc, the vias and the spreading, about 45-50 K/W) settle within seconds, so even a 10 s burst at 2.3 W reaches roughly **130-140 °C**.
- The design depends on the duty budget (DECISIONS 22). The layout should recover every kelvin it can (LR-09).

## 4. LR2021 core vs EVK (item 3)

| Pin | Cap | Side | Pin to cap pad (edge) | Route | GND via from the cap GND pad |
|---|---|---|---|---|---|
| 17 VBAT | C501 / C502 | F | 0.60 / 1.42 mm | F.Cu | **3.3 / 3.6 mm**, thermal-spoke ("starved") |
| 26 VDCC | C503 | **B** | 0.38 mm | via, then B.Cu; the VDCC net is 17.8 mm long to FB502 | 2.4 mm |
| 12 VDCC1 | C504 | **B** | 1.93 mm | 1 via | **GND pad on a floating 8.3 mm² B.Cu island** |
| 2 VPAX | C505 | **B** | 0.59 mm | the VPAX net is **24.7 mm, 0.2 mm wide, 12 vias**, and loops to y 106.9 | **GND pad unconnected** |
| 13 VPAX1 | C506 | **B** | 1.79 mm | 2 vias | **GND pad on the floating island** |
| 1 VR_PA | C509 | F | 0.59 mm | B.Cu 0.4 mm to the L502 cold end (per R4) | 1.07 mm (the open C509/C505 item) |

**SIMO inductor and LX.**
- L501 sits 2.08 mm from the pads (R1 passes).
- LXA and LXB are 0.3 mm F.Cu, 2.95 mm long, 1.0 mm apart, with a loop of about 3 mm². On F.Cu over In1 that is acceptable, and arguably better referenced than the EVK's In2.
- LXB at y 94.25 runs parallel to VPAX1 at y 94.75 (edge gap 0.25 mm) for about 2 mm. This is minor.

**RF pins.**
- L502 hot pad: 1.31 mm (R3 passes).
- L511: 0.79 mm (R5 passes).
- L503 (the first TX series element): 2.22 mm, against a rule of ≤ 2 mm. This is minor.

**TCXO.**
- XTA → R501 → OUT is 5.6 mm at 0.2 mm wide (R8 passes).
- The `LR_VPAX` F.Cu track runs 0.30 mm from TCXO_OUT, and a VPAX via sits 0.17 mm from it. That puts the switched SIMO output beside the 32 MHz reference (LR-11).

**GND_DCC.** Pin 15 GND has no dedicated DCC return. Its return goes through the EP, which is the EVK practice. That is fine once the caps above are grounded.

## 5. Mixed-signal (item 4)

- There is no digital copper on In1.
- On F.Cu, only SW_CTRL (1.8 mm, at the switch), LR_VR_PA, LR_VDCC and LNA_SD_R come within 0.8 mm of an RF line.
- These B.Cu tracks run directly under RF lines, with In1 between:

| Track | Runs under | Length |
|---|---|---|
| PA_EN | CPL_FWD, FWD_PAD, CPL_REV | 2.0-2.5 mm |
| SPI1_MOSI and SPI1_CS0 | LR_RFO, LR_RFI, LR_RFI_HF | 0.4-2.1 mm |
| RF_TOT_OK | LR_RX_IN | 2.8 mm |
| RF_LR_TX | LR_RX_IN and HF3 | 2-2.7 mm |
| RF_FWD_DET | PA_RFOUT | 0.4 mm |

  In1 is solid over all of them, so this is minor (R22 is not literally met).
- The detector ADC lines are long but filtered at the MCU: RF_FWD_DET is 85.5 mm with 6 vias, and RF_REF_DET is 67.6 mm with 3 vias. C531/C535 sit at the MCU, which follows R16.
- The R502-R509 rows are 1.5-3.4 mm from their pins (R22 asks for ≤ 2 mm). This is minor.
- The maze router left staircase segments of 0.05 mm on SW_CTRL, VDCC and VR_PA. They are cosmetic: 45° steps with no acid traps.

## 6. Manufacturability at JLC (item 5)

- **DRC: 1 error.**
  - The PA_EN via pair at (167.60, 113.05) / (167.25, 112.55) has a hole gap of 0.41 mm against the 0.5 mm rule. They are on the same net.
  - There are 0 courtyard overlaps; `courtyards_overlap` is set to error and passes.
  - The 15 `starved_thermal` warnings include C501, C502, C503, C504, C549, FL502 pads 3 and 4, and U506 pad 2.
  - There is 1 dangling via (LNA_SD at (209.30, 96.45)).
  - The 199 `lib_footprint_issues` are only library-path warnings, so they can be ignored.
- **Silk:** there are 32 `silk_over_copper` warnings. Reference designators sit on RF pads at L502, L511, L516, C566, R516, R517, R519, R533, R534 and L510. JLC clips silk on pads, but these references should still move.
- **EP paste:** U501 has 16 × 0.25 mm apertures (**7 %**), and U502 has 4 × 0.46 mm (**12 %**). Both are far below the usual 50-60 %. At 12 % the PA can float and tilt, and it joins less than an eighth of its EP.
- **Via-in-pad:** the EP vias are open on F (inside the EP mask) and tented on B. Solder will wick through the 0.3 mm holes and trap flux under the tent.
- **Pad gaps:** all passives are 0402, and no inter-part pad gap is below 0.25 mm.
- **Fiducials:** there are none. The board carries a 0.4 mm-grid LGA, 0.5 mm QFNs and an LQFP-100.
- **B.Cu assembly:** 37 parts are on B.Cu. They are the V3 MCU caps, Y101 and Y102, C4 (1210), U19 (SOT-23-6), and the four RF caps C503-C506. None is heavy, so double-sided assembly is already required by V3.

## 7. Findings

| ID | Sev | Finding | Measured evidence | Concrete fix |
|---|---|---|---|---|
| LR-01 | **blocker** | Three of the five SIMO output caps have no ground: C505 (VPAX), C504 (VDCC1) and C506 (VPAX1). The LR2021 DC-DC runs without output caps. | `padfrag.py`: C505 pad 2 has no pour and no track; the nearest B fill is 0.94 mm away and 0.4 mm². C504 and C506 pad 2 sit on a B.Cu island of 8.3 mm² at x 205.4-212.2, y 89.0-96.4 that has **0 vias**. That is one of the author's "2 zone islands". | **(a) C505:** shift the SPI1_MOSI B.Cu segment near (204.35, 100.3) 0.2 mm south, then put a 0.46/0.2 GND via at (204.35, 100.10), tented, touching the C505 GND pad end. C509's GND pad (F) then ties to the same via with a 0.3 mm F.Cu stub. That also closes the open "C509/C505" item. **(b) C504/C506:** move both to F.Cu (EVK practice) beside pins 12 and 13. Or, if they stay on B: move SPI1_SCK's B.Cu leg (208.80, 94.05)→(208.85, 96.70) east of x 212.3, rotate C504/C506 by 180°, and strap both GND pads with 0.3 mm B.Cu to the U501 B.Cu EP pad (x 207.45). `bestspot.py` finds no legal via within 2 mm of C506 as the board stands. |
| LR-02 | **blocker** | SPI1_MISO is open, so the radio cannot be read. | DRC: R505.1 (205.13, 88.09) to U1.31 (218.70, 106.53), with no copper. `probe.py` at a 0.15 mm clearance finds only a 66 mm detour with 5 vias. The pin-31 escape is cut by SPI1_MOSI's F.Cu jog at (218.4-219.0, 107.5-108.95), and R505 is fenced by the RF_TOT_OK B.Cu track at y 87.45. | Move the MOSI jog off the pin-31 axis. Drop MISO to a via at (218.70, 108.40) and run it on B.Cu parallel to the SCK diagonal (0.45 mm offset) up to a via above R505 at y ≈ 86.9 (north of RF_TOT_OK). Re-run `maze_v4` with SPI1_MISO first in `FIRST`. |
| LR-03 | **blocker** | LNA_SD (LR2021 DIO7 to the LNA) is open. R532 then holds the LNA in shutdown and RX is dead. | DRC: U501.11 (208.05, 95.75) to the track at (158.4, 105.9), 51 mm away. The escape via at (209.30, 96.45) is boxed in by SPI1_SCK (0.39 mm), LR_VDCC1 (0.43 mm), and the RF_PWR_EN and RF_LR_TX vias (0.76-0.78 mm). `probe.py` finds the west part (x 196 → 158) feasible: 43.8 mm along y 110.6-110.9, with F.Cu hops over PA_VCC. | Use the same core clearing as LR-01b, which opens a B.Cu channel down x ≈ 209.5 to y 110.9. Then follow the probe path west along y 110.6-110.9 and cross the PA_VCC wall (B.Cu x 194.2, y 87.8-112.5) on F.Cu at y ≈ 110.9. Route it on the same pass as LR-02. |
| LR-04 | **blocker** | The T/R switch CTRL is open. U507 pin 5 sees only C539, so the switch state is undefined and 30 dBm can enter the LNA path. | DRC: C539.1 (166.35, 95.92) to R526.2 (163.51, 112.00). The Q501, R526 and R527 side is routed; the switch side is not. | `probe.py` finds a path of 17.3 mm. Add a F.Cu stub to a via at (166.35, 96.75), which `spot.py` passes with 0.32 mm clearance. Run B.Cu down x 166.0-166.1 to y 105.8, then a 45° jog to (164.0, 110.1). Add a via at (163.5, 111.3), which `bestspot.py` passes, then a 0.7 mm F.Cu stub to R526.2. |
| LR-05 | **blocker** | Y501 (TCXO) pad 2 GND is open, so there is no 32 MHz reference. | `padfrag.py`: no pour and no track. The nearest GND via is 4.2 mm away. Spots east of the pad are blocked by the RF_LR_TX via (−0.14 mm) and the LR_VDCC B track. | Put a 0.46/0.2 GND via under the TCXO body at (208.90, 102.05), tented, 0.29 mm from pad 2 (`bestspot.py` passes), with a 0.2 mm stub. Also add a second via to the F.Cu GND fragment at 210.3-215.9 x 98.7-104.9, which has only 1 via. |
| LR-06 | major | QPC1022 pad 9 (centre GND) floats. Pads 1 and 3 are grounded, but switch isolation depends on the paddle. | DRC: the GND track at (168.40, 94.10) does not reach pad 9. No 0.46 via fits a 0.2 x 0.6 mm pad, and a via at (168.50, 94.00) would sit in pad 1. The footprint is still unverified (LS-03). | Rebuild the footprint from Qorvo's land drawing (LS-03). If the drawing confirms a 0.2 mm paddle, join pad 9 to pads 1 and 3 with an in-footprint copper shape (an F.Cu polygon that the footprint owns), and put 2 GND vias at the outer corners of pads 1 and 3, ≥ 0.25 mm beyond the pad edges. |
| LR-07 | major | Shunt and decoupling GND returns are long everywhere. R6 asks for ≤ 0.5 mm and R18 for ≤ 0.3 mm with 2 vias. | Nearest GND via to each cap's GND pad (`capgnd.py`): LPF shunts C541 / C542 / C543 at 1.19 / 2.45 / 1.60 mm. PA cold end C524 / C521 / C522 / C523 / C529 at 2.5 / 3.1 / 3.9 / 5.0 / 4.6 mm. C525 at 1.60 mm. C520 at 2.7 mm. VBAT C501 / C502 at 3.3 / 3.6 mm. Detector pad and termination resistors at 0.8-2.1 mm. Every listed pad is above 0.5 mm. At 437 MHz, about 1.5 nH of pour path is 4 Ω, against 3.6 Ω for the 100 pF cold-end cap, so the L507 cold end is not RF-grounded. | Add 2 × 0.46/0.2 GND vias at the outer end of every RF shunt and cold-end GND pad. `bestspot.py` finds legal spots at the pad for C541, C542, C543, C524 and C525. For C501 and C502, add vias at (208.50, 89.87) and (209.60, 89.90), both checked by `spot.py`. Change the GND pad connection to solid, not thermal, for C501, C502 and the LPF caps. |
| LR-08 | major | The via fence and edge stitching are well short of R9 and R24. | 22 % of the RF length is fenced on both sides at ≤ 2 mm pitch, and 56 % on at least one side. 10 nets are at 0 % (§2). Top board edge: 7 GND vias within 1.5 mm in the RF half, with a maximum gap of **40 mm**. Bottom edge: **none**. Left edge: maximum gap 7.5 mm. | Re-run `rf_lines.py` with fences on both sides at 1.5 mm pitch, 1.25 mm from the line centre. Add edge stitching at 2.5 mm pitch, 0.8 mm in from the edge, along the whole perimeter of x < 213. Add a fence ring around the 2.4 GHz block (HF1-HF4) at 1.5 mm. |
| LR-09 | major | The PA thermal path is below R14. | 2 GND vias within 1.5 mm of the body (rule ≥ 10). F.Cu GND covers 48 % of the 10 x 10 mm square. 9 × 0.3 mm EP vias give 18.1 K/W. Tj is estimated at 166-197 °C at 2.3 W continuous, and about 130-140 °C after a 10 s burst. | Raise the EP field to 4 × 4 vias of 0.25 mm drill at 0.7 mm pitch (12 K/W, hole gap 0.45 mm, needs the board rule at 0.4 mm), or keep 3 × 3 and add a ring. Put 12 × 0.6/0.3 GND vias in the F.Cu pour on a 3.0 mm-radius ring around the body. Pour solid F.Cu over the free side bands (x 186-190, y 97-99.5 and y 89.5-92). Optionally open B.Mask over 8 x 8 mm under U502 for a thermal pad. |
| LR-10 | major | EP paste and via-in-pad are not specified. | Paste coverage is 7 % on U501 and 12 % on U502. The EP vias are open on top and tented on bottom. | Order JLC "via-in-pad: epoxy filled + capped" (POFV) for the EP vias. On 4-layer JLC charges extra for it (memory). Then use windowpane paste: **U502**, 4 × 0.95 mm squares at ±0.60 mm, for **50 %**. **U501**, 4 × 1.30 mm at ±0.90 mm, for **49 %**. If the vias stay open, keep the apertures 0.15 mm clear of the barrels. That caps U502 at about 25 %, which is a further reason for POFV. |
| LR-11 | major | The SIMO outputs are routed long and thin, and VPAX runs past the TCXO. | LR_VPAX: 24.7 mm, 0.2 mm wide, 12 vias, routed down to y 106.9, **0.30 mm from TCXO_OUT** and with a via 0.17 mm from it. LR_VDCC: 17.8 mm on B.Cu, with a via that cuts In1 under the L502 hot pad. C503 and C505 sit on B.Cu behind a via (the author's known deviation). | Put C503 (pin 26) and C505 (pin 2) on F.Cu at the pins, as on the EVK. Route VPAX pin 2 → FB503 directly on In2 as a 0.4 mm track (about 8 mm, 2 vias) with the +3V3 pour cut back 0.3 mm, as R2 allows for LX. Route VDCC pin 26 → FB502 the same way. Keep both routes ≥ 1 mm from TCXO_OUT and LR_XTA. |
| LR-12 | major | Isolation between PA input and output above U502 is weak for a 17-20 dB stage. | Only 2 GND vias separate the input column (x 190-194) from the output column (x 184). C529 22 µF sits between them at (187.9, 85.7). | Move C529 to (182.3, 85.7), beside C523 on the cold-end side. Put a GND via row at x 188.0 from y 85.0 to 92.3 at 1.0 mm pitch, about 8 vias, in solid F.Cu GND. |
| LR-13 | major (experimental port) | The 2.4 GHz network is not lumped. | HF4 (L515 → C564) is 5.95 mm long, which is **32° at 2.44 GHz** (λg 67 mm). HF3 is 4.6 mm and HF2 is 3.1 mm. Fence coverage on HF2 and HF3 is 0-7 %. The pour gap of 0.6-1.1 mm raises Z to 55-57 Ω. | Re-place C564 to abut L515 (gap < 0.5 mm), as on the EVK. Shorten HF2 and HF3 to under 1.5 mm each. Fence the block. If that cannot fit, leave the port DNP for rev 1 (DECISIONS 16 already allows it). |
| LR-14 | minor | DRC hole-to-hole error. | The PA_EN via pair at (167.60, 113.05) / (167.25, 112.55) has a hole gap of 0.41 mm, and both vias are on the same net. | Delete the via at (167.25, 112.55) and end its B.Cu track on the other via. |
| LR-15 | minor | Antipads next to RF lines on In1. | LR_VDCC via at (202.32, 93.75): 0.34 mm from LR_RFO and clipping the L502 pad. +3V3 via at (168.95, 95.25). LNA_SD_R via at (161.45, 106.15). | The VDCC via goes away with LR-11. Move the other two vias ≥ 0.8 mm from the line edge, for example the +3V3 via to (169.3, 96.2). |
| LR-16 | minor | Stubs. | The R530 branches on SAW_OUT and LNA_OUT_DC are 4.7 mm and 4.8 mm at 0.25 mm wide. The FL502 branches are **3.75 mm** each (not about 2 mm): LNA_OUT_DC from (175.9, 108.0) and RX_POST from (181.1, 108.0). | Delete R530 and both branches, as the schematic change already intends. FL502: move it down 1.0 mm to centre (178.5, 106.25), which brings pads 2 and 5 to y 106.25 and the stubs to about 1.8 mm. Or delete FL502 and R533 and run the lane straight. |
| LR-17 | minor | LPF inductors are coaxial. | L508 and L509 are both at rot 180 and collinear on y 88.61, with a pad gap of 1.52 mm (the rule limit). | Rotate L509 by 90° (pads vertical on x 162.65) and bend RF_ANT to suit. Or move L509 to x 162.3 for a gap of ≥ 2.0 mm. |
| LR-18 | minor | Placement distances slightly over the rules. | L503 to the RFO tip: 2.22 mm (≤ 2). C517 / L506 to the PA input pins: 6.5 / 4.1 mm (≤ 3; folded match). R516 / R517 / R521 to the coupler pins: 1.81-1.89 mm (≤ 1.5). R505 to pin 21: 3.4 mm (≤ 2). | Accept these at 437 MHz, but simulate the 6.5 mm into the PA-input match (DECISIONS 17). Pull R516, R517 and R521 in by 0.4 mm on the next pass. |
| LR-19 | minor | The R10 tuning ladder is missing. | The only DNP shunt on the PA output is C527, at TP503. There are no pads at 6, 8 or 12 mm. | Add DNP 0402 shunt pads on PA_RFOUT at 6, 8 and 12 mm from the pin tip, on the x 183.1 and x 179.9 legs of the U-fold. |
| LR-20 | minor | Two open-line 90° corners. | SW_ANT at (168.0, 88.61). SW_TX at (169.3, 94.5). | Mitre them with `rf_lines.py`. They have no electrical effect at 437 MHz. |
| LR-21 | minor | Digital B.Cu runs parallel under RF. | §5: PA_EN under CPL_FWD (2.5 mm), SPI1_MOSI and CS0 under the RFO/RFI pins (2.1 mm), RF_TOT_OK under LR_RX_IN (2.8 mm). In1 is solid over all of them. | Cross at 90° where the reroute allows. No action is required while In1 stays solid. |
| LR-22 | minor | Silk on RF pads and overlapping references. | 32 `silk_over_copper` and 26 `silk_overlap` warnings. | Hide the RF passive references (done in `finish`, but U-refs remain) and move the U501, U502, U504, J501 and FL502 references off the pads. |
| LR-23 | minor | No fiducials. | The `mfg.py` search finds none. | Add 3 F.Cu fiducials (1 mm copper, 2 mm mask) at about (153.5, 116.0), (212.0, 85.0) and (243.0, 116.0). |
| LR-24 | minor | RF parts on B.Cu. | 4 RF caps (C503-C506) are on B.Cu, out of 37 B-side parts. None is heavy (largest: C4 1210, U19 SOT-23-6). | Move C503-C506 to F.Cu (LR-01 and LR-11). Bottom-side assembly stays because of the V3 parts. |
| LR-25 | minor | The PA_VCC run is referenced to the +3V3 plane. | 39 mm of 1.0 mm B.Cu sits under In2 +3V3. | Accept, because the U503 slew limits di/dt. Optionally add 2 × 100 nF +3V3-to-GND caps near (194.2, 100) and (194.2, 110). |
| LR-26 | minor | Pour islands and single-via fragments. | 11 F/B GND islands with 0 vias (8 of them under 0.4 mm² at J5). 9 fragments with 1 via, including a 59 mm² B.Cu fragment at 178.5-206.2 x 110-117 that holds U19 GND. | Set island removal to "below 1 mm²" on v4_gnd_top and v4_gnd_bottom. Add ≥ 3 stitching vias to every fragment above 5 mm², or let the LR-08 edge row do it. |

## 8. The author's open items, mapped

| Open item | Finding | Fix (summary) |
|---|---|---|
| DRC: two PA_EN vias too close | LR-14 | Delete the via at (167.25, 112.55). |
| SPI1_MISO | LR-02 | Clear the MOSI jog, then route on B.Cu beside SCK. |
| /RF/LNA_SD | LR-03 | Clear the core B.Cu, then route along y 110.6-110.9. |
| /RF/SW_CTRL | LR-04 | Via (166.35, 96.75), B.Cu x 166, via (163.5, 111.3). |
| /RF/LR_VDCC1 FB502 → cap via | LR-01, LR-11 | Moving C504 to F.Cu removes the via. Otherwise, a 0.25 mm F.Cu stub from FB502.2 (211.70, 98.02) to the via at (209.40, 95.45). |
| U507 pad 9 | LR-06 | Rebuild the footprint, add an in-footprint GND shape and corner vias. |
| C509/C505 GND via | LR-01a | Shift MOSI, then via at (204.35, 100.10). |
| Y501 pad 2 | LR-05 | Via under the body at (208.90, 102.05). |
| 2 zone islands | LR-01b, LR-26 | The B.Cu island under the core is the floating C504/C506 ground. |
| TX match folded | §2 | Acceptable: no crossings, isolation 7.8 mm (but see LR-12). |
| LXA/LXB on F.Cu | §4 | Acceptable. |
| VPAX/VDCC caps on B.Cu | LR-11, LR-24 | Move to F.Cu. |
| FL502 stubs | LR-16 | They measure 3.75 mm, not about 2 mm. |
| R530 bypass trace | LR-16 | Delete with R530. |
| EP paste 7-12 % | LR-10 | POFV plus a 50 % windowpane. |
| 2.4 GHz not an EVK copy | LR-13 | — |
| RF clearance 0.2 mm + 0.5 mm keep-back rule | §2 | Correct: 50-52 Ω. |

## 9. Order of work

1. Clear the core: move C503-C506 to F.Cu and move the SCK leg (LR-01, LR-11, LR-24).
2. Re-run `maze_v4`, putting SPI1_MISO, LNA_SD and SW_CTRL first in `FIRST` (LR-02, LR-03, LR-04).
3. Add the hand vias for Y501, C505/C509 and the shunt GND (LR-05, LR-07).
4. Fence and edge stitching (LR-08), then the PA via ring and row, C529, and the EP field and paste (LR-09, LR-10, LR-12).
5. Make the QPC1022 footprint (LR-06).
6. The minors.

Re-run DRC with `--severity-all` and `rfgeo.py`, `fence.py`, `padfrag.py` and `islands.py` from this folder. The gate for round 2 is:
- DRC: 0 errors and 0 unconnected items;
- `padfrag.py`: no output;
- `fence.py`: ≥ 80 % of RF length fenced on both sides;
- `capgnd.py`: every RF shunt GND via ≤ 0.5 mm from its pad.
