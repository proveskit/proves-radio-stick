# Radio Stick V4: JLC order notes

The layout depends on fab options that the Gerbers do not carry. Set each one below on the JLC quote
and check it again on the order confirmation. Source: `reviews/review-layout-r2.md` (LR2-02, LR2-03,
LR2-04) and the board as built by `tools/build_v4.sh`.

## PCB options

| Option | Value | Why |
|---|---|---|
| Layers | 4 | F.Cu signal and RF, In1 GND, In2 +3V3, B.Cu signal and GND |
| Stackup | **JLC04161H-7628** (impedance-controlled) | The 0.36 mm RF microstrip is 50.4 ohm over the 0.2104 mm 7628 prepreg to In1. |
| Thickness | 1.6 mm | Part of JLC04161H-7628 |
| Outer copper | 1 oz | |
| Inner copper | 0.5 oz | 1 oz inner is optional: it lowers the PA junction by about 10 K (review section 4) |
| Surface finish | **ENIG** | The QPC1022 has 0.2 mm LGA pads; HASL is not flat enough for them |
| Via covering | **Epoxy filled and capped (POFV)**, whole board | Vias sit in pads (counts below); a tented open via there wicks solder away from the pad |
| Min via | 0.20 mm hole / 0.30 mm pad | One via: the QPC1022 paddle (U507 pad 9). No 0.15 mm holes. |
| Other vias | 598 at 0.46/0.20 mm, 6 at 0.56/0.30, 153 at 0.60/0.30 (757 board vias); EP via pads: U501 25 and U508 2 at 0.46/0.20, U502 9 at 0.56/0.30 | All in JLC's standard via class |
| Min track / space | 0.127 mm / 0.127 mm | |
| Impedance control | Yes: 50 ohm microstrip, W 0.36 mm on F.Cu, reference In1 | |
| Board size | 94.4 x 32.9 mm | |
| Mask / silk | Green / white | Any colour; the B.Mask opening under the PA is intentional (see below) |

**Wrong stackup.** JLC04161H-3313 puts a 0.0994 mm prepreg under F.Cu. The same 0.36 mm line is
then **30.9 ohm**, and every RF match on the board is wrong. Do not accept a 3313 substitution.

**POFV on 4 layers.** JLC includes POFV free only on 6 to 20 layer boards. On 4 layers it is a paid
option, and its availability for this stackup must be confirmed on the 4-layer quote. If it is not
offered, the choices are a 6-layer build (free POFV, new stackup and new line widths) or a layout pass
that moves the in-pad vias at least 0.35 mm off their pads. Do not order a 4-layer board with tented
vias in pads.

Vias in or touching pads on this board (`census.py` on the built board): 87 board vias touch an SMD pad (40 with the hole inside the pad, 47 with the ring touching it), plus 37 via pads inside footprints (U501 25, U502 9, U508 2, U507 1).

**B.Mask opening under the PA.** An 8 x 8 mm square of B.Cu GND is bare by design under U502
(LR2-05), for a gap pad or a stick-on heatsink. The GND vias inside it are filled and capped
with the rest of the board. No part and no paste sits there.

## Assembly options

- Assemble the top and the bottom side: the bottom carries 38 parts (C529 0805, C503-C506,
  Y101, Y102, C4 1210 and others). Fiducials FID4 and FID5 are on B.Cu; FID1-FID3 on F.Cu.
- Stencil: one per side. The EP paste is a 2 x 2 windowpane of about 50 % (DECISIONS row 33).
- Files: `production_files/GERBER-proves_radio_stick_V4.zip`, `BOM-proves_radio_stick_V4.csv`,
  `CPL-proves_radio_stick_V4.csv`.

### Consigned parts (not in the JLC BOM)

From `production_files/CONSIGN-proves_radio_stick_V4.csv`. Send these to JLC as consigned parts,
or fit them by hand after assembly.

| Part | Designators | Footprint | Qty |
|---|---|---|---|
| TA0692A | FL501 | Filter_SAW-6_3.8x3.8mm | 1 |
| 47nH | L507 | L_1008_2520Metric | 1 |
| 1.6nH | L514 | L_0402_1005Metric | 1 |
| 17.8 | R511 | R_0402_1005Metric | 1 |
| 61.9 | R516, R518 | R_0402_1005Metric | 2 |
| 71.5 | R522, R535 | R_0402_1005Metric | 2 |
| RF probe | TP501, TP502, TP503, TP504, TP505, TP506 | TestPoint_RF_1.0x1.0mm_GND | 6 |
| RF probe | TP507, TP508 | TestPoint_Pad_1.0x1.0mm | 2 |
| LR2021IMLTRT | U501 | QFN-32-1EP_5x5mm_P0.5mm_EP3.7x3.7mm_Vias5x5_0.2 | 1 |
| TQP7M9106 | U502 | QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm_Vias3x3_0.3 | 1 |

R511, R516/R518 and R522/R535 have no stocked part at that value (DECISIONS row 32). U501 (LR2021) and U502 (TQP7M9106) have no LCSC number in the schematic, so they are consigned too. TP501-TP508 are
probe pads, not parts: delete them from the consign list if JLC asks.

## Checks before ordering

1. **QPC1022 land pattern (LR2-02, unverified).** `tools/make_qpc1022_footprint.py` draws 0.2 mm
   pads on a 0.4 mm grid and a 0.2 x 0.6 mm centre paddle. Nobody has checked that against Qorvo's
   drawing. Open the QPC1022 datasheet's "PCB Mounting Pattern" page, or the LCSC/EasyEDA footprint
   of **C22405219**, and compare pad size, pitch, paddle size and pin-1 orientation. Record the result
   as a DECISIONS row. A wrong grid puts 30 dBm on the wrong pads.
2. **QPC1022 stock.** LCSC showed only 18 in stock at the review. Reserve them, or buy them and
   consign them, before the order.
3. **CPL rotations.** `tools/jlc_export.py` has no known JLC rotation offset for these packages:
   D_SOD-323, Filter_Mini-Circuits_FV1206-1, L_0402_1005Metric, PinHeader_2x07_P1.27mm_Vertical, Qorvo_DFN-8-1EP_2x2mm_P0.5mm_Vias2_0.2, Qorvo_QPC1022_LGA-9_1.1x1.5mm, R_0603_1608Metric, SOT-353_SC-70-5, SOT-363_SC-70-6, U.FL_Hirose_U.FL-R-SMT-1_Vertical. They go out at offset 0. In JLC's placement preview, check pin 1 of every part on
   those packages, and fix the rotation in the CPL before you confirm.
4. **Quote options.** On the quote, confirm 4 layers, JLC04161H-7628, 1.6 mm, ENIG, POFV, impedance
   control, 1 oz outer / 0.5 oz inner, min via 0.2 mm, and two-sided assembly.
5. **Files are current.** `production_files/` must come from the committed board:
   `kicad-cli pcb drc --severity-all --refill-zones` gives 0 errors and 0 unconnected, then
   `tools/jlc_export.py` (from `proves_radio_stick_V4/`, in the KiCad 10 container).
6. **Firmware duty budget.** The PA reaches 159-168 C in still air at 2.3 W continuous with
   theta_jc 22 K/W. Until a heatsink or gap pad sits on the B.Mask window, keep PA_PWR_EN on for at
   most 50 % of any 3-minute window in open air, 25 % in a closed case (review section 4, LR2-05).
