# Radio Stick V4: JLC order notes

The layout depends on fab options that the Gerbers do not carry. Set each one below on the JLC quote
and check it again on the order confirmation. Source: `reviews/review-layout-r2.md` (LR2-02, LR2-03,
LR2-04), DECISIONS rows 38-41 and the board as built by `tools/build_v4.sh`.

## PCB options

| Option | Value | Why |
|---|---|---|
| Layers | **6** | F.Cu signal and RF, In1 GND (RF reference), In2 signal with GND fill, In3 +3V3, In4 GND, B.Cu signal and GND |
| Stackup | **JLC06161H-7628** (impedance-controlled) | F.Cu / 7628 prepreg 0.2104 mm (er 4.4) / In1 / core 0.4 / In2 / 7628 prepreg 0.2028 / In3 / core 0.4 / In4 / 7628 prepreg 0.2104 / B.Cu (jlcpcb.com/impedance). The 0.36 mm RF microstrip over In1 sits on the same prepreg as on the 4-layer JLC04161H-7628, so it stays 50.4 ohm. |
| Thickness | 1.6 mm | Part of JLC06161H-7628 (1.57 mm of copper and dielectric) |
| Outer copper | 1 oz | |
| Inner copper | 0.5 oz | 1 oz inner lowers the PA junction by 4 K with the gap pad and the perimeter band, and 9 K on a bare board (`tools/v4_thermal.py`); 2 oz by 8 K and 17 K. Take it only if JLC offers JLC06161H-7628 with that inner copper, because the 0.2104 mm prepreg sets the RF line |
| Surface finish | **ENIG** | The QPC1022 has 0.2 mm LGA pads; HASL is not flat enough for them. ENIG is also the bare finish on the edge band |
| Via covering | **Epoxy filled and capped (POFV)**, whole board | Vias sit in pads (counts below); a tented open via there wicks solder away from the pad. JLC includes POFV free on 6 to 20 layers |
| Min via | 0.20 mm hole / 0.30 mm pad | One via: the QPC1022 paddle (U507 pad 9). No 0.15 mm holes. |
| Other vias | 584 at 0.46/0.20 mm, 6 at 0.56/0.30, 322 at 0.60/0.30 (912 board vias; the perimeter fence and the PA band rows are the 0.60/0.30 ones); EP via pads: U501 25 and U508 2 at 0.46/0.20, U502 9 at 0.56/0.30 | All in JLC's standard via class |
| Min track / space | 0.127 mm / 0.127 mm | |
| Impedance control | Yes: 50 ohm microstrip, W 0.36 mm on F.Cu, reference In1 | |
| Edge plating | **No** | The perimeter band is surface copper on F.Cu and B.Cu, 0.3 mm in from the routed edge; a clamp or rail needs no plated edge (see below) |
| Board size | **99.0 x 37.5 mm** (layout r5, DECISIONS row 41) | |
| Mask / silk | Green / white | Any colour; the B.Mask opening under the PA and the mask openings all round the edge are intentional (see below) |

**Wrong stackup.** JLC06161H-3313 (and the default 6-layer build) puts a 0.0994 mm prepreg under F.Cu,
and JLC06161H-1080 a 0.0764 mm one. The same 0.36 mm line is then about **31 ohm** or lower, and every RF
match on the board is wrong. Do not accept a substitution for JLC06161H-7628.

Vias in or touching pads on this board (`census.py` on the built board): 88 board vias touch an SMD pad (38 with the hole inside the pad, 50 with the ring touching it), plus 37 via pads inside footprints (U501 25, U502 9, U508 2, U507 1).

**B.Mask opening under the PA.** An 8 x 8 mm square of B.Cu GND is bare by design under U502
(LR2-05), for a gap pad or a stick-on heatsink. The GND vias inside it are filled and capped
with the rest of the board. No part and no paste sits there.

**Perimeter GND band (DECISIONS rows 39, 41).** Bare GND copper runs all the way round the board, 0.3 to
2.3 mm in from the routed edge, on F.Cu and B.Cu. The solder mask is open from the edge to 2.3 mm in, all
round. Next to the PA the band is deeper: on B.Cu over x 162.0-199.5 and on F.Cu over x 161.5-172.2 it
runs down to y 86.4 (4.4 mm from the top edge). A fence of 0.6/0.3 mm GND vias runs along the middle of
the band at 2.0 mm pitch (132 vias, largest step 1.99 mm) and ties it to In1, In2, In4 and the outer
pours; the PA bands add staggered rows. Only GND vias sit in a band (a DRC rule enforces it), so metal
that touches the band touches GND and nothing else. The band is unbroken; there is no gap any more.
The In3 +3V3 plane stops 0.5 mm inside the band, so the board edge is GND on every copper layer. No
edge plating: a clamp or rail grips the surface copper, which keeps the order on standard options.

**Enclosure contact.** The board's edges can sit in an aluminium rail, card guide or clamp held at
40 C or cooler, on either face, anywhere round the board. B.Cu is clear of parts all round. On F.Cu,
two connectors sit over the band: J3's body along the bottom edge (x 212.6-239.5) and J12's USB-C shell
on the right edge (y 93.5-104.2; the shell is GND). A clamp on the F.Cu face lands clear of those two;
the F.Cu stretch at x 161.5-172.2 on the top edge, next to the PA, is the best landing. USB-C still
protrudes 0.16 mm past the right edge and J3's face is flush with the bottom edge, as on r4. Mounting
holes H1 (154.1, 112.0), H2 (242.5, 112.0), H3 (154.1, 100.75) and H4 (242.5, 87.0) are where they were
on r4; the edge is now 5.3 mm (left), 5.3 mm (right), 7.5 mm (bottom) and 5.0 mm (top) from them. Dry
contact of about 2000 W/m2K is assumed, so grease or a thin pad on the rail is margin. The 8 x 8 mm
B.Mask window under the PA takes a 1 mm gap pad (k 3 W/mK or better) to the enclosure wall. With the
gap pad and the band in contact on both faces, the model gives Tj 119 C at 2.3 W, theta_jc 22 K/W and
0.5 oz inner copper (115 C with 1 oz); see `tools/v4_thermal.py`.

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
| RF probe | TP501, TP502, TP503, TP504, TP505, TP506 | TestPoint_RF_1.0x1.0mm_GND | 6 |
| RF probe | TP507, TP508 | TestPoint_Pad_1.0x1.0mm | 2 |
| LR2021IMLTRT | U501 | QFN-32-1EP_5x5mm_P0.5mm_EP3.7x3.7mm_Vias5x5_0.2 | 1 |
| TQP7M9106 | U502 | QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm_Vias3x3_0.3 | 1 |

The stock swaps of DECISIONS row 40 moved R511 (18), R516/R518 (62), R522/R535 (75) and L514 (1.5nH)
onto JLC stock, so they are no longer consigned. U501 (LR2021) and U502 (TQP7M9106) have no LCSC number
in the schematic, so they are consigned. TP501-TP508 are probe pads, not parts: delete them from the
consign list if JLC asks. The BOM, CPL and consign CSVs are generated by `tools/jlc_export.py`. They match `.gitignore`'s `*.csv`, so they are
committed with `git add -f`; regenerate them before the order.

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
4. **Quote options.** On the quote, confirm 6 layers, JLC06161H-7628, 1.6 mm, ENIG, POFV (free on 6
   layers), impedance control, 1 oz outer / 0.5 oz inner, no edge plating, min via 0.2 mm, and two-sided
   assembly.
5. **Files are current.** `production_files/` must come from the committed board:
   `kicad-cli pcb drc --severity-all --refill-zones` gives 0 errors and 0 unconnected, then
   `tools/jlc_export.py` (from `proves_radio_stick_V4/`, in the KiCad 10 container).
6. **Firmware duty budget.** On 6 layers the bare board still reaches about 145 C in still 25 C air
   at 2.3 W continuous with theta_jc 22 K/W, and 181 C in a closed 40 C case (`tools/v4_thermal.py`).
   Until the gap pad and the edge clamp are fitted, keep PA_PWR_EN on for at most 50 % of any 3-minute
   window in open air, 25 % in a closed case (review section 4, LR2-05).
