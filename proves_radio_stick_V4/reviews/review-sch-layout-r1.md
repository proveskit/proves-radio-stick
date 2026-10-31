# Radio Stick V4: pre-layout schematic and floorplan review, round 1 (principal RF/PCB layout)

Replaces the V3 file of the same name that was copied into this folder at `c07f66a`. That file is in git history.

**Goal restated.** V4 swaps V3's EByte E22 module for a native Semtech LR2021 and an OreSat C3-style discrete front end that puts 30 dBm at 437 MHz on the SMA. The stick keeps V3's 4-layer JLC04161H-7628 stackup (0.2104 mm prepreg from F.Cu to In1 GND, In2 power, ENIG), V3's MCU island on the right and the vertical SMA J2 in the top-left corner. The RF section takes the E22's area on the left. Michael allows the board to grow to about 95 mm. This review asks two questions: does the RF sheet fit, and can it be laid out as captured?

**Evidence sources** (all read or run this session; scripts are rerunnable):
- Schematic: branch `claude/project-thread-oj2pfu` at `ab3a75e`. I read `tools/gen_v4_schematic.py` `build_rf()` and the 2.4 GHz block 9. The part list (150 parts, 9 DNP) comes from `rf.kicad_sch` and is saved in `/home/claude/scratch/v4lr1/rfparts.tsv`.
- Board: `proves_radio_stick_V4.kicad_pcb`, which still carries V3 copper, read with pcbnew through `kc.sh`. Scripts: `/home/claude/scratch/fpinfo.py` and `/home/claude/scratch/v4lr1/parts.py`, which dumps parts, nets, zones and the J2/H1/H3 pads.
- Courtyards: `/home/claude/scratch/v4lr1/cy.py`. It loads every RF footprint from the KiCad 10 library and sums courtyard bounding boxes by block.
- Floorplan check: `/home/claude/scratch/v4lr1/floorplan.py` (run `python3 -I floorplan.py`). It reports each block's rectangle and density, checks overlaps between blocks and against fixed parts and the board edge, and finds **0 overlaps**.
- 50-ohm lines: `/home/claude/scratch/v4lr1/z0.py`, which applies Hammerstad-Jensen microstrip and Wadell's elliptic-integral GCPW formula.
- Thermal vias: `/home/claude/scratch/v4lr1/thermal.py`.
- Semtech e788v01a EVK, KiCad port: `evk.py`, `evk2.py`, `evkdens.py` and `evkcore.py` in the same folder. They extract the LR2021 neighbourhood, the EP vias, the RF trace widths and the placement density.
- Pad geometry of every RF footprint, including the project's QPC1022: `/home/claude/scratch/v4lr1/pads.py`.
- Part facts: `/home/claude/research/rf-parts.md`, `DECISIONS.md` and `reviews/review-sch-ee-r1.md`.
- No datasheet was fetched in this round. Anything not measured is tagged (memory) or (unverified).

## 1. Measured board facts that drive the layout

- **Outline:** x 164.95..245.55, y 84.25..117.24 (80.6 x 32.99 mm).
- **Stackup in the file:**
  - F.Cu 0.035 mm.
  - 0.2104 mm FR4 (εr 4.5 in the file).
  - In1 0.0152 mm.
  - 1.065 mm core.
  - In2 0.035 mm.
  - 0.2104 mm.
  - B.Cu.
- **Zones today:**
  - In1 GND over the whole board.
  - In2 +3V3 over the whole board, plus a GND island at 215-220.3 x 93.3-101.
  - B.Cu GND over the whole board.
  - F.Cu GND for x < 216.1.
  - An F.Cu **keep-out rule area at 168.5-182.3 x 85.6-89.8**, left from the E22 antenna.
- **Rules:**
  - Minimum track and clearance 0.127 mm. Minimum via 0.4/0.2 mm. Annular ring 0.13 mm.
  - The RF netclass is 0.36 mm track, 0.5 mm clearance, 0.8/0.4 vias, with the patterns `/RF_ANT` and `Net-(U3-ANT)` only.
  - The PWR5V netclass is 0.4 mm and covers VBUS, RF_VCC and RF_5V_IN.
- **Fixed parts:**
  - **J2 SMA:** centre pin (169.2, 88.61), pad 2.05 mm. GND legs at (±2.54, ±2.54) from the centre pin. Courtyard 165.0-173.4 x 84.4-92.8. The centre pin can be approached from the right or from below, through a 2.8 mm gap between the GND legs.
  - **Holes:** H3 at (168, 100.75) and H1 at (168, 112.0), courtyard 5 mm.
  - **5 V radio cluster, which stays:**
    - Top side: C5/C6/FB1 at 202.3-211.3 x 114.2-117.2.
    - Bottom side: U19 TPS22918 (204.1, 113.6), C4 100 µF 1210 (208.4, 114.0), C79/C80/R95.
  - **Right limit of the RF zone:** SW1, J3 and the MCU courtyard start at x 212.6.
- **Freed by the E22:**
  - The U3 courtyard bounding box is 173.4-212.3 x 87.3-114.2, which is 1046 mm².
  - TP1-TP7 add about 81 mm².
  - The usable left zone (x 165.15..212.4, y 84.55..116.94) is 1530 mm². Take away J2, H1, H3 and the 5 V cluster (144 mm²) and the 5.35 mm column beside the holes below J2 (114 mm², too narrow for RF). That leaves **1272 mm² usable**.
- **MCU interface pins** (U1 LQFP-100 at (222.2, 98.85)):
  - SPI1 PA5/PA6/PA7/PC4 and RF1_IO2 PC5 are on the bottom edge (pins 30-34, x 218.2-220.2, y 106.5).
  - RF1_RST PE3 is pin 2, on the left edge.
  - RF1_IO0/IO1 PB9/PB8 are pins 96/95, on the top edge.
  - RF1_TX_EN PA2 is pin 25, bottom-left.
  - RF_FWD_DET, RF_REF_DET and RF_TOT_OK are PD11/PD12/PD13 (pins 58-60) on the **right** edge (x 229.9).

## 2. Fit arithmetic

Courtyard sums come from `cy.py`, which reads the real KiCad 10 footprints of the current schematic.

| Block | Parts | Courtyard mm² |
|---|---|---|
| A LR2021 core (U501, R502-R509, FB501-503, C501-C509, L501) | 22 | 83.7 |
| B TCXO (Y501, R501, FB504, C510) | 4 | 14.3 |
| C TX match + drive pad (L502-L505, C512-C516, R510-R513, TP501) | 14 | 30.1 |
| D PA + supply (U502, C517-C528, L506, L507, R514/R515, U503, RT501, R545, TP502/503/507) | 23 | 114.1 |
| E Coupler + 2 detectors (U504-U506, R516-R525, C530-C537) | 21 | 63.3 |
| F T/R switch + LPF (U507, C538-C543, R526-R529, L508/L509, TP504) | 14 | 37.4 |
| G RX (FL501, FL502, U508, C544-C549, L510, L511, R530-R536, TP505/506) | 20 | 88.9 |
| H TX gate + time-out (U509-U511, D501, R537-R546, C550-C553, TP508) | 18 | 62.5 |
| I 2.4 GHz port (L512-L517, C560-C566, J501 U.FL) | 14 | 48.2 |
| **Total** | **150** | **542.3** |

**Reference densities, measured on Semtech's e788v01a EVK.**
- The RF section under the shield holds 55 parts with 73.9 mm² of body area in 337 mm². That is **22 %**.
- The ±6 mm box around the LR2021 holds 42 parts with 64.3 mm² in 144 mm². That is **45 %**. This is the densest region on that board, and it uses 0201 parts.

**At 80.5 mm:**
- 542 / 1272 = **43 % across the whole zone**. Every block, including the PA output match, the LPF, the detectors and the TX logic, would have to be packed at the density Semtech uses only around the chip.
- **The topology does not fit either.** The TX chain is a straight run from the switch to the LR2021 RFO pins:
  - coupler 3.7 mm;
  - C526/C527/TP503 2.4 mm;
  - the PA output line to the C525 shunt, which the sheet note sets at about 10 mm;
  - PA 5.35 mm;
  - PA input 4.0 mm;
  - pad 2.1 mm;
  - match about 6 mm;
  - gaps.
- That adds up to about **39 mm**. With the LPF and switch beside J2 and the LR2021 core against the MCU, the straight run available at 80.5 mm is **20.2 mm** (switch TX pad x 182.5 to RFO pad tip x 202.75). The missing 19 mm would have to be folded into a 32.4 mm-tall board that also holds the RX lane, the two detector chains and the LPF.
- **Verdict: it does not fit.** Moving the TX logic to B.Cu still leaves the zone at 38 %.

**At 94.5 mm** (left edge moved 13.90 mm, from 164.95 to 151.05; J2, H1, H3 and L2 move with it; everything from x 194 rightward stays where it is):
- The zone is 1981 mm². Take away the fixed parts (144) and the column beside the holes (114). That leaves 1723 mm² usable.
- 557 mm² (542 plus proposed Q501, see LS-01) / 1723 = **32 %**.
- The floorplan below puts it in 1441 mm² of block rectangles at an average of 39 %. The tightest blocks are:
  - the LR2021 core at 53 %, the EVK's own core density;
  - the 2.4 GHz network at 55 %;
  - the TX match at 44 %.
- The straight TX run is 34.2 mm (switch TX pad x 168.6 to RFO tip x 202.75). A single U-fold in the PA output line, about 6 mm of extra path, closes the gap.
- Without the 2.4 GHz port the board is at 30 %, and the HF corner frees up.
- **Recommendation: grow to 94.5 mm** (see LS-02). 90 mm would meet the 30 % area target only if the TX logic went to B.Cu, and it would still need two folds in the TX line.

## 3. Floorplan (94.5 mm board, all coordinates in board mm, all parts on F.Cu)

**Topology.**
- The RF sections form one loop: U501 RFO → TX row → switch → RX column and lane → U501 RFI.
- J2 and the LPF sit outside the loop. The REV detector also sits outside, in the top band, because the BDCN-20-13+ coupled ports leave on opposite sides of the main line.
- The FWD detector, the PA bias, the switch pin caps and the PA output fold sit inside the loop.
- The TX gate, the time-out circuit, U503 and the 5 V cluster sit outside, in the bottom band.
- No RF line crosses another. That holds **only after LS-01**: with the QPC1022 as captured, the loop cannot be drawn without a crossing.

| Block | Anchor (centre, rot) | Rectangle x0..x1, y0..y1 | Courtyard / area | Notes |
|---|---|---|---|---|
| J2 SMA (moved) | (155.30, 88.61) | 151.1..159.5, 84.4..92.8 | fixed | line enters from the right at y 88.61 |
| H3 / H1 (moved) | (154.10, 100.75) / (154.10, 112.00) | 151.6..156.6 | fixed | |
| F1 LPF + L2 ESD | L2 at the J2 pin, then C543, L509, C542, L508 along y 88.61; C541 and TP504 on the vertical ANT drop at x 168.0 | 159.6..168.6, 85.0..92.2 | 24.4 / 65 (38 %) | L508 and L509 at least 1.5 mm apart, or turned 90° to each other |
| F2 T/R switch U507 | (168.00, 94.50) rot −90 | 166.9..169.1, 93.6..95.4 | 3.9 | ANT up, TX (pad 8 after LS-01) right, RX (pad 4) left, CTRL/EN/VDD down |
| F3 C538, C539, C540 at the switch pins | (168.3, 97.0) | 166.5..170.1, 95.5..98.5 | 5.8 / 11 (54 %) | the dividers and Q501 go to block H |
| E1 coupler U504 | (172.00, 94.50) rot 180 | 170.15..173.85, 92.6..96.4 | 14.1 | pin 1 in, bottom-right; pin 4 out, top-left; FWD pin 6 down (inside); REV pin 3 up (outside) |
| E2 REV pad + U506 LT5534 | U506 ≈ (176.5, 88.0) | 170.5..180.5, 84.6..92.4 | 24.6 / 78 (32 %) | pad R521-R523 at pin 3; at least 2.5 mm from the ANT drop and the TX row |
| E3 FWD pad R516-R519, C530 | at pin 6 | 170.4..179.3, 96.6..100.4 | 9.9 / 34 (29 %) | |
| E4 FWD U505 LT5534, R520, C531-C533 | U505 ≈ (176.0, 103.0) | 170.4..184.0, 100.6..105.6 | 14.7 / 68 (22 %) | 14.7 mm from the PA centre |
| D6 C526, TP503, C527 | on the TX row y 94.5 | 173.9..179.3, 92.6..96.4 | 8.3 | TP503 above the line, C527 below |
| D5 PA output U-fold + C525 | path: tip (185.63, 94.5) → left 2.5 → down 4.3 → left 3.2; C525 there at (179.9, 98.8); up to 94.5 | 179.4..183.6, 94.0..99.6 | 1.9 | about 10 mm to C525, as simulated (rule R10) |
| D2 PA U502 TQP7M9106 | (188.00, 94.50) rot 180 | 185.33..190.68, 91.83..97.18 | 28.6 | RFin pins 4/5 face right, RFout 14-16 left; via field per LS-04; B.Cu solid under it |
| D3 collector feed: L507, C524, C521, C522, C523 (+22 µF, LS-13) | L507 vertical, hot end on the line about 1.4 mm from the pin tips, ≈ (184.3, 92.2) | 180.6..190.7, 84.6..91.7 | 24.0 / 72 (33 %) | top band, outside the loop |
| D4 PA bias R514/R515 at Iref pin 18 (186.04, 95.75), RT501 at the EP, R545 | | 184.0..190.7, 97.3..101.5 | 13.5 / 28 (48 %) | |
| D1 PA input C517, L506, C518, C519, TP502, C520 at Vbias pin 1 (189.96, 95.75) | line y 94.5 | 190.7..194.7, 84.6..97.5 | 16.8 / 52 (33 %) | shunts above the line |
| C TX match L502-L505, C507-C516, TP501 + pad R510-R512 | series parts on y 94.5, shunts above; L502 vertical above the RFO node at about (201.9, 93.1) | 194.7..202.0, 84.6..95.1 | 33.9 / 77 (44 %) | R513 deleted (LS-05) |
| A LR2021 core U501 | (205.60, 95.00) rot 90 | 202.0..212.4, 84.6..98.2 and 207.0..212.4, 98.2..101.0 | 83.7 / 157 (53 %) | RF pins face left; SPI on top (R502-R509 at y 89.5-91.0); SIMO L501 vertical at (211.0, 93.75); VBAT C501 at pin 17 (207.35, 92.55); C503 at pin 26 |
| B TCXO Y501 | (208.6, 102.6) rot 90, OUT pad (208.05, 101.9) | 207.0..212.4, 101.1..107.5 | 14.3 / 35 (41 %) | XTA pin 4 (205.35, 97.45) through R501 is about 5.2 mm; 23 mm from the PA |
| I1 2.4 GHz network | out of pins 31/32 (x 202.75, y 96.25/96.75), going down | 201.6..206.9, 98.2..107.0 | 25.6 / 47 (55 %) | the tightest block; see LS-07 |
| I2 J501 U.FL | (204.00, 109.60) | 201.78..206.22, 107.05..112.15 | 22.6 | clear of C5 (y 114.2) |
| G1 RX column | from the switch pad 4: left to x 162.3, then down. FL501 (162.3, 99.4) rot −90; C544; U508 TQP3M9036 (162.3, 104.4) rot −90; L510 perpendicular at pin 7; C547; TP505 | 158.5..166.4, 93.6..110.6 | 44.5 / 134 (33 %) | 2 mm clear of H3 |
| G2 RX lane, y 108.0 | FL502 + R533 (DNP filter and bypass), R534-R536 pad near the LNA, 50-ohm line, TP506 | 166.4..197.6, 105.8..110.6 | 32.6 / 150 (22 %) | |
| G3 RX match rise | C548, C549, L511 in a column at x ≈ 200, entering RFI pin 29 (202.75, 95.25) from the left | 197.6..201.5, 95.8..110.6 | 7.9 / 58 (14 %) | 0.75 mm below the TX line only at the pins, as on the EVK |
| H TX gate + time-out + switch dividers + Q501 | U509/U511/U510 ≈ (170-185, 113.8) | 158.0..194.0, 110.8..116.9 | 80.5 / 220 (37 %) | logic only; C1/C3 (+3V3 bulk, root sheet) already sit here at 176.7-183 x 114.6-116.6 |
| U PA switch U503 + C528 + TP507 | U503 ≈ (197.9, 113.8) | 194.2..201.6, 110.8..116.9 | 20.9 / 45 (46 %) | next to RF_VCC (U19, C4, C5) |

**Signal flow.**
- **TX**, right to left along y 94.5: U501 pins 27/28 → L502 node → L503 → C512 → L504‖C514 → L505 → TP501/C516 → R510/R511/R512 → C517 → L506 → U502 pins 4/5 → U502 pins 14-16 → L507 hot end → U-fold → C525 → C526 → TP503/C527 → U504 1→4 → U507 RF2 → ANT → up x 168.0 → C541 → L508 → C542 → L509 → C543 → L2 → J2.
- **RX:** J2 → LPF → U507 ANT → RF1 → down the x 162.3 column (FL501, C544, U508, C547) → east along y 108 (FL502/R533, the pad) → up the x ≈ 200 column (TP506, C548, C549, L511) → U501 pin 29.
- The two paths meet only at U501 and U507.

**5 V PA supply.**
- RF_VCC comes from U19 (B.Cu 204.1, 113.6), with C4 100 µF (B.Cu 208.4, 114.0) and C5/C6.
- RF_VCC feeds U503 at (197.9, 113.8) with C528 at its VIN. PA_VCC leaves U503 as a **1.0 mm B.Cu track** running north along x ≈ 194.2. It crosses the RX lane and the drive pad line at 90°, under In1.
- The track comes up to F.Cu at about (194.2, 87.0) and runs west in the top band to the L507 cold end, where C524 100 pF, C521 1 nF, C522 100 nF, C523 10 µF and the new 22 µF sit, smallest nearest.
- Vbias (pin 1) and R514 tap from that node.
- The B.Cu track must stay out of the 10 x 10 mm copper area under U502 (183-193 x 89.5-99.5).
- The LNA's L510 runs on +3V3 (EE-04) and takes +3V3 from In2 with a via at C545.

## 4. 50-ohm line on JLC04161H-7628 (F.Cu over In1, h = 0.2104 mm)

`z0.py` applies Hammerstad-Jensen microstrip with Wheeler's thickness correction, and Wadell's conductor-backed CPW formula, which uses complete elliptic integrals and assumes zero thickness. JLC lists 7628 at εr 4.4 (memory); the board file uses 4.5. Both are shown below.

| Geometry | εr 4.4 | εr 4.5 |
|---|---|---|
| Microstrip, t = 35 µm, W for 50 Ω | **0.365 mm**, εeff 3.33 | 0.359 mm |
| Microstrip, t = 45 µm (plated) | 0.357 mm | 0.351 mm |
| GCPW, gap 0.20 mm, t = 0 | 0.376 mm | 0.369 mm |
| GCPW, gap 0.25 mm, t = 0 | 0.389 mm | 0.382 mm |
| W 0.36 mm, pour 0.5 mm away (microstrip) | 50.4 Ω | ≈ 49.8 Ω |
| W 0.36 mm, GCPW gap 0.20 / 0.25 (t = 0; real t lowers this by about 1-2 Ω) | 51.2 / 52.3 Ω | |

**Use W = 0.36 mm with the GND pour held 0.5 mm away**, which is the existing RF netclass. It behaves as fenced microstrip at 50 ± 1 Ω, and an etch error in the gap cannot detune it. A GCPW option is W 0.36 mm with a 0.20 mm gap (about 50 Ω), if a tighter layout needs it.

**Pads.**
- KiCad's 0402 pads are 0.62-0.64 mm wide and 0.54-0.59 mm long: 35.7 Ω for 0.56 mm, which is 0.55° at 437 MHz.
- 0603 pads are 0.95 mm wide (27.2 Ω for 0.875 mm, 0.9°). The 1008 choke pad is 2.2 mm wide, and the J2 pin pad is 2.05 mm (14.9 Ω, about 0.6 pF to In1, about 27 dB return loss).
- At 437 MHz these steps are electrically negligible. Run the 0.36 mm line straight into each pad, with no taper and **no In1 cut-outs under the pads**.
- The steps matter only on the 2.4 GHz port, where an 0402 pad is 3° long. Copy the EVK's short-trace layout there.
- λg at 437 MHz is 376 mm, and 10 mm of line is 9.6°. The C525 spacing is therefore a real matching element.

**Via fence.** λg/20 at the 5th harmonic (2185 MHz) is 3.8 mm, and at 2.44 GHz it is 3.4 mm. Use 0.56/0.3 GND vias at **≤ 2.0 mm pitch** on both sides of every 50-ohm line, with the via centres 0.5-0.7 mm outside the pour edge.

## 5. Placement rules the layout must meet

Each rule gets a measured value and a pass/fail at the placement gate.

| # | Rule | Source | Criterion |
|---|---|---|---|
| R1 | SIMO inductor L501 away from U501 | AN1200.66 via rf-parts.md §1.4; EVK L11 | Pad-to-pad gap ≥ 1.5 mm and ≤ 4 mm. The plan gives 2.07 mm. |
| R2 | LXA/LXB on an inner layer; LXA→GND_DCC→VBAT loop minimal | AN1200.66; EVK routes LX on In2 at 0.25 mm | LX on In2 at 0.25 mm, with the +3V3 plane cut back 0.3 mm. Vias 0.46/0.2 at least 0.2 mm from the pads. C501 within 1.5 mm of pin 17. |
| R3 | VR_PA choke L502 | AN1200.66; EVK L1 | Perpendicular to the RFO trace. Hot end on the RFO node within 1.5 mm of the pin 27/28 tips (EVK: 1.28 mm). On the side away from RFI. 47 pF (C507/C508) at the cold end. |
| R4 | VR_PA decoupling | AN1200.66; EVK C28 | C509 1 nF within 1.5 mm of pin 1. VR_PA runs from pin 1 to the L502 cold end on B.Cu, 0.4 mm wide (it cannot cross the RFO/RFI lines on F.Cu), with 2 vias at each end. L512 (HF choke) taps pin 1 directly. |
| R5 | RFO pins 27 and 28 joined at the pads; first match element ≤ 2 mm; RFI match L511 ≤ 2 mm from pin 29 | AN1200.66 ("both LF outputs tied"); EVK L2 at 2.2 mm, L4 at 1.18 mm | Measured from the pad tip. |
| R6 | Supply decoupling at the pins (VBAT 17, VDCC2 26, VPAX2 2, VDCC1 12, VPAX1 13), bead after the cap | EVK (C31/C32/FB14, C30, C29, C34/FB12, C33/FB13) | Cap pad ≤ 1.5 mm from the pin. GND via ≤ 0.5 mm from the cap's GND pad. |
| R7 | U501 EP ground | EVK: 36 vias 0.4/0.2 at 0.63 pitch | ≥ 25 vias 0.46/0.2 at 0.75 pitch (LS-04). Paste windows ≤ 60 %, clear of the vias. |
| R8 | TCXO | preferences (crystal within 5 mm), AN1200.66 (bead on VCC) | XTA → R501 → Y501 OUT ≤ 6 mm, with GND guard and no RF line parallel to it. FB504/C510 at Y501 pin 4. ≥ 20 mm from the PA EP centre (plan: 23 mm), so the PA's warm-up transient does not pull the 0.5 ppm reference. |
| R9 | 50-ohm lines | §4; preferences "RF line ... no vias, pour keepout, via fence" | 0.36 mm wide, 0.5 mm pour clearance. Fence at ≤ 2.0 mm pitch. No via on any RF net. In1 unbroken under every RF line, pad and the J2 entry. Bends mitred or arcs. ≥ 1 mm from the board edge. |
| R10 | PA output match spacing | Qorvo PCB900 sets placement distances (C8 at 243 mil = 6.2 mm, C9 at 275 mil at 940 MHz; rf-parts §2.2); sheet note puts C525 at about 10 mm | C525 at the simulated distance ±0.25 mm along the line (start: 10.0 mm). Add DNP shunt-C pads at about 6, 8 and 12 mm as a tuning ladder. |
| R11 | Collector choke L507 | Qorvo PCB900 topology | Hot end ≤ 1.5 mm from the pin 14-16 tips. Perpendicular to the output line. Cold-end caps in the order 100 pF → 1 nF → 100 nF → 10/22 µF, outward. |
| R12 | PA input | Qorvo PCB900 | Pins 4 and 5 joined at the pads. C517/L506 ≤ 3 mm from the pins. |
| R13 | PA input/output isolation | 17-20 dB gain, oscillation risk | ≥ 5 mm between the input network and the output network except through U502. A GND via row between them. No DNP bypass trace around the PA (LS-05). |
| R14 | PA thermal | 2.3-3 W dissipated (DECISIONS 22); `thermal.py` | EP vias per LS-04. Solid F.Cu GND with no thermal reliefs on the EP-connected GND pins, and ≥ 10 GND vias 0.56/0.3 in that pour within 1.5 mm of the body. In1 and B.Cu solid over ≥ 10 x 10 mm under U502. No B.Cu parts and no B.Cu tracks in that square. |
| R15 | Heat-sensitive parts away from the PA | LT5534 slope drift (memory); TCXO | LT5534 U505/U506 ≥ 12 mm from the PA centre (plan: 14.7 and 13.2 mm). LNA ≥ 20 mm (plan: 26 mm). |
| R16 | Coupler and detectors | BDCN-20-13+ directivity is only 12-13 dB (rf-parts.md coupler section), so the layout must not add coupling | Pad first parts (R516, R521) ≤ 1.5 mm from pins 6 and 3. LT5534 ≤ 10 mm from the coupler. REV chain ≥ 2.5 mm from the ANT drop and the TX row, fenced. C531/C535 (ADC RC) at the MCU's PD11/PD12, not at the detector. |
| R17 | T/R switch | QPC1022 eval BOM | C538 2.2 nF ≤ 1 mm from VDD pin 7. C539/C540 at CTRL/EN. GND pads 1, 3, 9 to the pour with vias ≥ 0.2 mm from the pads. |
| R18 | LPF | 5th-order 0.1 dB Chebyshev values assume no mutual coupling | L508 and L509 ≥ 1.5 mm apart, or at 90° to each other. Each shunt C has its own 2 GND vias ≤ 0.3 mm from its pad. The LPF output (J2 side) is ≥ 15 mm from the PA output network (plan: 20 mm). |
| R19 | J2 transition | J2 footprint | Enter between the right-hand GND legs at y 88.61. GND stitching vias around all four legs. |
| R20 | SAW FL501/FL502 | SAW in/out isolation | No trace under the body. Each GND pad has its own via. Input and output lines leave on opposite sides. R533 straddles the FL502 in and out pads with stubs ≤ 1 mm. |
| R21 | LNA | Qorvo TQP3M9036 broadband board | L510 at pin 7, perpendicular to the output line. C545 at the L510 cold end. EP vias per LS-04. |
| R22 | Digital away from RF | AN1200.66 (470 Ω at the chip) | R502-R509 ≤ 2 mm from their pins. SPI, DIO7/8 and detector lines on B.Cu, crossing RF lines only at 90° under In1. Never run parallel under an RF line. |
| R23 | Keep-outs | V3 board | Delete the F.Cu E22 antenna rule area at 168.5-182.3 x 85.6-89.8 (LS-09). No silk on RF pads or lines. |
| R24 | Perimeter and RF-zone stitching | preferences | GND vias ≤ 3 mm apart along the board edge and around each block boundary; on GND, ≥ 1.2 mm from non-GND pads. |
| R25 | RF probe pads TP501-TP506 | preferences (test access) | Pad sits on the line, with no stub. GND pad or via within 1.5 mm (LS-11). |

## 6. Findings

| id | sev | block | finding | evidence | concrete fix |
|---|---|---|---|---|---|
| LS-01 | blocker | T/R switch | **The TX/RX loop cannot be laid out on one layer with the switch as captured.** Pads are numbered counter-clockwise. On U501 the order runs RFO (27/28), then RFI (29), with nothing between them. On U507 it runs ANT (2), RF1 (4), CTRL/EN/VDD (5-7), RF2 (8). With TX on RF1 and RX on RF2, keeping both the U501 body and the ANT branch outside the loop puts the two cyclic orders in opposite senses. One RF line must then cross the other or change layer. Rotation cannot fix this; only a mirror could. | `pads.py`: QPC1022 pads 2 (−0.4, 0), 4 (0, +0.6), 5-7 (+0.4, …), 8 (0, −0.6). U501 pins 27/28/29 adjacent on one side. The netlist has SW_TX on pad 4 and SW_RX on pad 8. | Swap the RF1/RF2 nets: SW_TX → pad 8 (RF2), SW_RX → pad 4 (RF1). Invert CTRL so that low means TX. Add Q501 2N7002 (SOT-23): gate on PA_EN, drain on SW_CTRL. Feed R526 from +3V3 instead of PA_EN, and keep R527 10k to GND (1.65 V = RX when Q501 is off). The fail-safe is unchanged: PA_EN low, a time-out or a cold start leaves the antenna on RX. The rise time is 10k x 100 pF = 1 µs. Update the note on block 6. The same argument applies to any standard-numbered QPC1022 land pattern, so it holds once LS-03 is fixed. |
| LS-02 | blocker | board | The RF sheet does not fit the 80.5 mm board. | §2: 542 mm² of courtyard in 1272 mm² usable (43 %), against the EVK's 22 % RF and 45 % core densities. The straight TX run needed is about 39 mm; 20.2 mm is available. | Grow to **94.5 mm**: left edge to x 151.05, with J2, H1, H3 and L2 shifted −13.90 mm. Michael's outline call (he allowed about 95 mm). The board stays inside JLC's ≤ 100 x 100 mm price tier (memory). Log it in DECISIONS.md. |
| LS-03 | major | T/R switch | The `proves_rf:Qorvo_QPC1022_LGA-9_1.1x1.5mm` land pattern is drawn from the package size and has not been checked against Qorvo's drawing (its own descr says UNVERIFIED). Its pads are 0.2 x 0.2 mm on a 0.4 mm grid, with copper gaps of 0.2 mm. The stencil area ratio is 0.2² / (4 x 0.2 x 0.1) = **0.50**, below the 0.66 needed for reliable release with a 0.1 mm stencil (IPC-7525, memory). Centre pad 9 (0.2 x 0.6) is GND, but no via fits it. | `pads.py` dump of the footprint. | Get the Qorvo package and land drawing (ra005160 / eval board) and rebuild the footprint from it. If the land is 0.2 mm, set paste apertures ≥ 0.25 mm or order a 0.08 mm stencil, and get JLC to confirm the process. Rerun the chirality check (LS-01) on the real pad order. |
| LS-04 | major | U501, U502, U508 EPs | The exposed pads need vias inside the pad, and the preference default is "no via-in-pad" (DECISIONS 14 is a **CALL**). The KiCad `_ThermalVias` footprints give U501 only 9 vias of 0.2/0.5 at 1.0 mm (the EVK has 36). U502 gets 9 of 0.2/0.5 at 1.1 mm, about **26 K/W** from the EP to B.Cu. U508's `Qorvo_DFN-8-1EP_2x2mm` has **no** EP vias, although DECISIONS 14 lists U508 among the parts with them. | `pads.py`, `evk2.py`, `thermal.py`: per 0.2 mm via 235 K/W, per 0.3 mm via 163 K/W (plating 25 µm, memory). | Michael rules on EP-only via-in-pad. Recommend open vias, tented on B.Cu (as the KiCad footprints already do), with segmented paste, and no vias in any other pad. Then make project-local footprints: **U502** 3 x 3 vias 0.3/0.56 at 1.0 mm (hole-to-hole 0.7 mm, meeting the 0.5 mm rule), which gives 18 K/W and ≈ 25 K less junction rise at 3 W than 0.2 mm vias. **U501** 5 x 5 vias 0.2/0.46 at 0.75 mm, like the EVK. **U508** 2 vias 0.2/0.46 at 0.7 mm. |
| LS-05 | major | TX, RX | Two DNP bypasses form loops. R513 (LR_TX_OUT → PA_OUT_M) needs a trace about 15 mm long around the PA. Unfitted, it leaves open stubs on the PA input and on the 30 dBm output net, and a feedback path around 17-20 dB of gain. R530 does the same around the LNA, but shorter. | Netlist: R513 1 = LR_TX_OUT, 2 = PA_OUT_M (DNP). R530 SAW_OUT → LNA_OUT_DC (DNP). Plan: the U502 input pad is at x 190.4 and the output network is at x 173.9-183.6. | Delete R513. Do the PA-bypass test with a coax pigtail from TP501 to TP503 (needs LS-11) after lifting C517/C526. Keep R530 only if it can sit straight across U508 with stubs ≤ 1.5 mm; otherwise delete it too. Update DECISIONS 18/25. |
| LS-06 | major | rules | The RF netclass patterns (`/RF_ANT`, `Net-(U3-ANT)`) match none of V4's RF nets. RF_ANT is now a global label, so its net is `RF_ANT`. After sync, about 35 RF nets would get Default rules (0.2 mm / 0.15 mm). PA_VCC is not in PWR5V. | `kicad_pro` netclass_patterns. | RF patterns: `RF_ANT`, `LR_RFO`, `LR_RFI`, `TXM*`, `LR_TX_OUT`, `PA_IN_*`, `PA_RFIN`, `PA_RFOUT`, `PA_OUT_M`, `SW_TX`, `SW_RX`, `SW_ANT`, `LPF_M`, `SAW_OUT`, `LNA_IN`, `LNA_RFOUT`, `LNA_OUT_DC`, `RX_POST`, `LR_RX_IN`, `RXM1`, `CPL_*`, `FWD_PAD`, `FWD_RF`, `REV_PAD`, `REV_RF`, `LR_RFO_HF`, `LR_RFI_HF`, `HF*`, `RF_ANT_HF`. Add a PWR5V_PA class (1.0 mm) for `PA_VCC`. |
| LS-07 | major | 2.4 GHz port | Block 9 (J501 + 13 passives, 48 mm²) was added after DECISIONS 16 ("2.4 GHz port unused, no connector"), and that row was never changed. Its network must leave pins 31/32 between the RX match rise (x ≤ 201.5) and the TCXO line, which is the most crowded 10 mm on the board (block I1 at 55 %). It also shares VR_PA. | `gen_v4_schematic.py` block 9. `floorplan.py` I1 is 25.6 mm² in 46.6 mm². DECISIONS 16. | Michael decides keep or drop for rev 1. If kept: place the TCXO first and copy the EVK's L7/L8/C13-C20 geometry (rotated 180°) down from pins 31/32 to J501 at (204.0, 109.6). Fix DECISIONS 16. If dropped: the board stays at 94.5 mm with margin (30 %). |
| LS-08 | major | thermal | The sheet note now gives 2.3-3 W for the PA (DECISIONS 22). θjc is 22 °C/W (ambiguous in rf-parts §2.2). With 26 K/W of vias and a board-to-air estimate of 15-25 K/W for a 94.5 x 33 mm 4-layer in still air (estimate), the junction rise for continuous TX is about 3 W x 65 K/W ≈ **190 K**, above the 170 °C abs max at room ambient. | rf-parts §2.2; `thermal.py`. | Do layout rules R14 and R15 and LS-04, which cut the rise by about 25 K. Keep the duty budget on RT501/PA_TEMP and the 10 s time-out. Add an ATP line: thermocouple on the U502 B.Cu square, at 30 dBm with a 10 s on / 50 s off duty, for 10 min (monitor-in-test). Optional: a B.Mask opening of 8 x 8 mm under U502 for a thermal pad to an enclosure. |
| LS-09 | major | board | V3 copper is still on the board and must go before placement: the U3 footprint and its B.Cu routes, TP1-TP7, C7, the F.Cu antenna keep-out rule area (168.5-182.3 x 85.6-89.8), the F.Cu GND zone outline (164.0-216.1) and the B.Cu/In zones, which need redrawing to the new outline. | `parts.py` zone dump: 1094 tracks. | Do it in the sync script (the V3 `sync_v3_pcb.py` pattern). Redraw the outline and the zones for x 151.05. |
| LS-10 | minor | core | R14 (4.7k, RF1_IO0) on B.Cu at (204.91, 95.6) sits inside U501's planned B.Cu EP pad (204.35-206.85 x 93.75-96.25), and R15 (207.45, 96.0) clips the via field. These are V3 E22 pull-ups. | `fpinfo.py` dump. | Move R14/R15/R5 to B.Cu at x ≥ 210, or delete R14 (BUSY is a push-pull output) and R15 (DIO5 has an internal pull-up, rf-parts §1.6). |
| LS-11 | minor | test | The TP501-TP506 RF probe pads (`TestPoint_Pad_1.0x1.0mm`) have no GND companion, so they cannot take a probe ground or the LS-05 pigtail. | Footprint has a single pad. | Use a 2-pad footprint: 1.0 mm signal pad on the line plus a GND pad 1.5 mm away with 2 vias. Or a DNP U.FL footprint at TP501 and TP503. |
| LS-12 | minor | detectors | RF_FWD_DET and RF_REF_DET go to PD11/PD12 on the MCU's far (right) edge, about 55 mm from U505/U506. | Pin map; U1 pins 58-59 at x 229.9. | Route on B.Cu. Keep R520/R525 at the detectors and move C531/C535 to the MCU pins. |
| LS-13 | minor | PA supply | The only bulk within 25 mm of U502 is C523 (10 µF 0805). C4 (100 µF) is at U19, about 30 mm of track away, and the PA steps from 0.45 to 0.8 A when keyed. | Schematic block 4; plan §3. | Add a 22 µF X5R 1206 (or 0805, 10 V) at the L507 cold end, in parallel with C523. |
| LS-14 | note | footprints | Generic footprints carry vendor parts, and none is checked against its vendor drawing: TQP7M9106 on KiCad QFN-24 4x4 EP 2.7 (the Qorvo EP size is unverified); TA0692A on the Golledge 3.8 x 3.8 SAW land (pad 1 is 2.2 mm wide); BDCN-20-13+ on `Filter_Mini-Circuits_FV1206-1` (the in/out diagonal and pin 3/6 coupled ports are (memory)). | `pads.py`. | Check each against the vendor drawing before placement. A pin swap on the coupler would move the REV detector to the inside of the loop and the FWD detector to the outside. The floorplan supports either. |
| LS-15 | note | +3V3 | C1 100 nF and C3 47 µF (+3V3, root sheet) stay at 176.7-183 x 114.6-116.6, about 30 mm from the LR2021 VBAT bead. The LR2021 draws about 119 mA at +22 dBm (EE r1). | `fpinfo.py`. | Optional: move C3 to the FB501 input in block A. |

**Order for Michael's rulings:**
1. LS-02, the 94.5 mm outline.
2. LS-04, EP-only via-in-pad.
3. LS-07, keep or drop the 2.4 GHz port.

**Order for the schematic fixes:**
1. LS-01, the switch swap plus Q501.
2. LS-05.
3. LS-06.
4. LS-11.
5. LS-13.

Floorplan placement (the human gate) can start once LS-01, LS-02 and LS-03 are closed.
