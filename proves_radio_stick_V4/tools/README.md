# V3 build tools

Everything here runs with KiCad 10's Python (`pcbnew`) and `kicad-cli`, for example in
the `kicad/kicad:10.0` container. Freerouting 2.1.0 (`freerouting.jar`) and a JDK are
needed for the routing step.

| Step | Command (from `proves_radio_stick_V3/`) | What it does |
|---|---|---|
| 1. Schematic | `python3 tools/gen_v3_schematic.py` | Builds the V3 schematic from V2: MCU block, decoupling, crystals, buttons, STDC14, USB ESD, LEDs, pull-ups |
| 1b. Sheet layout | `python3 tools/tidy_v3_schematic.py` | Moves each block to its place on the A3 sheet (power row on top, then MCU support, MCU, radio, connectors), draws titled frames, adds design notes and fills the title block. Moves whole connected clusters only, keeps every UUID and net; refuses to run twice. Check: the `kicad-cli sch export netlist` output must not change |
| 2. Netlist | `kicad-cli sch export netlist --format kicadxml -o v3.net.xml proves_radio_stick_V3.kicad_sch` | |
| 3. Sync + place | start from V2's board, then `cd tools && python3 sync_v3_pcb.py ../v3.net.xml` | "Update PCB from schematic", clears the RP2350 island, places parts from `v3_placement.py` |
| 4. Prep | `kicad-cli pcb drc --format json -o drc0.json proves_radio_stick_V3.kicad_pcb` then `python3 tools/route_v3.py prep drc0.json <V2 board>` | Drops dangling V2 stubs, restores V2's VBUS run, pre-routes U4's VBUS feed, adds island pours, locks power/RF copper |
| 5. DSN | `python3 tools/route_v3.py dsn v3.dsn` | Specctra export without the outer pours, plus a via-to-via clearance rule |
| 6. Route | `javac -proc:none -cp freerouting.jar tools/FreeroutingHeadless.java` then `java -cp freerouting.jar:tools FreeroutingHeadless v3.dsn v3.ses 80 [via_cost ripup_cost]` | Freerouting's batch router with the inner planes closed to tracks; keeps the pass with the fewest open connections. Results vary run to run: try a few cost pairs (50 100, 20 100, 50 300, 30 60) and keep the best |
| 7. Import | `python3 tools/route_v3.py ses v3.ses && python3 tools/route_v3.py finish` | Imports the session, spreads vias to the 0.5 mm hole rule, adds GND stitching (and a via in every GND fragment), refills |
| 6. Close | DRC to JSON, then `python3 tools/maze_v3.py --from-drc drc.json` | Grid maze router for whatever is still open; ties +3V3/GND ends to their plane when a point-to-point path does not exist |
| 9. Order files | `python3 tools/jlc_export.py` | Gerbers, drills, BOM and CPL into `jlcpcb/` in V2's format |

Freerouting's own command line ignores the pass limit and never writes the session
file in 2.1.0, which is why `FreeroutingHeadless.java` drives the router directly.

# V4 board tools

Same container as V3. All commands run from `proves_radio_stick_V4/tools/`
with KiCad 10 python unless marked plain python. Start from the committed V3-derived board
(`git checkout ecaecd0 -- ../proves_radio_stick_V4.kicad_pcb` restores it) and run the steps in order, or run them all with
`RUN=<kicad wrapper> ./build_v4.sh <netlist.xml> [workdir]`.

Freerouting (`route_v4.py dsn` and `ses`, driven as in V3 steps 5-7) is kept for experiments: on V4 it stalled
with about 170 connections open, so the grid maze router closes the board instead.

| Step | Command | What it does |
|---|---|---|
| S1. Schematic | `git show c07f66a:proves_radio_stick_V4/proves_radio_stick_V4.kicad_sch > ../proves_radio_stick_V4.kicad_sch && rm -f ../rf.kicad_sch && python3 gen_v4_schematic.py` | Writes `rf.kicad_sch` (one A1 sheet, blocks from `sch_build.py`, geometry in `sch_geom.py`) and tidies the root; part numbers come from `v4_supply.csv` |
| S2. Overlap check | `kicad-cli sch export svg -o svg ../proves_radio_stick_V4.kicad_sch`, then `python3 sch_overlap.py ../rf.kicad_sch svg/proves_radio_stick_V4-RF.svg ../proves_radio_stick_V4.kicad_sch svg/proves_radio_stick_V4.svg` (plain python) | Reports text that overlaps text, wires, bodies, pins or frames, and frames outside the border; exit 1 on any finding |
| S3. Netlist diff | `python3 netlist_diff.py old.net.xml new.net.xml` (plain python) | Lists component and net differences between two kicadxml netlists, ignoring net names KiCad makes up for unconnected pins |
| 0. Footprints | `python3 make_ep_footprints.py` | EP via-field variants of the U501/U502/U508 footprints in `proves_rf.pretty` (review LS-04), with a 2 x 2 windowpane paste stencil of about 50 % (LR-10) |
| 0a. Probe pads | `python3 make_tp_footprint.py` (plain python) | `proves_rf:TestPoint_RF_1.0x1.0mm_GND` for TP501-TP506: 1.0 mm signal pad and a GND pad 1.0 mm away |
| 0b. Switch | `python3 make_qpc1022_footprint.py` (plain python) | QPC1022 land pattern with a 0.30/0.20 mm via in the centre GND paddle (LR-06, LR2-04); the pad grid is still unverified against Qorvo's drawing |
| 0c. Rules | `python3 v4_rules.py` (plain python) | RF netclass clearance 0.2 mm plus `proves_radio_stick_V4.kicad_dru`: pours keep 0.5 mm from RF copper, 0.3 mm (outer) and 0.5 mm (In1-In4) from the board edge; the QPC1022 paddle via clearance; only GND vias inside the bared edge bands; detector pad nets join the RF class |
| 1. Netlist | `kicad-cli sch export netlist --format kicadxml -o v4.net.xml ../proves_radio_stick_V4.kicad_sch` | |
| 2. Sync + place | `python3 sync_v4_pcb.py v4.net.xml` | Netlist sync, clears the E22 region, moves the left edge to x 151.1, places from `v4_placement.PLACE` |
| 2b. Six layers | `python3 v4_stackup.py` (plain python) | Turns the V3-derived 4-layer board into 6 copper layers with the JLC06161H-7628 stackup, ENIG and filled, capped vias (DECISIONS row 38). The later pcbnew steps need In3/In4; step 7b runs it again |
| 3. RF lines | `python3 rf_lines.py` | Every RF net as scripted 0.36 mm F.Cu with mitred corners, then GND via fences (groups `rf_lines`, `rf_fence`; re-runnable) |
| 4. Pours | `python3 v4_zones.py` | Deletes the E22 keep-out and V3 outer pours; full-board F.Cu/B.Cu GND; moves V3's +3V3 plane from In2 to In3; full-board GND on In2 (round its tracks) and In4; a B.Cu no-track area under the PA square, an 8 x 8 mm B.Mask opening under U502 (heatsink pad, LR2-05), and an In2 no-track area over Y101/Y102 + 1 mm (LR2-01); the top-edge thermal bands (DECISIONS row 39): B.Cu x 162-177.9 and 179.6-199.5 (the gap holds the REV detector's +3V3 via) and F.Cu x 161.5-172.2, 0.3-2.1 mm from the edge, each a no-track, no-footprint rule area with the mask opened from the edge |
| 5. Prep | DRC to `drc0.json`, then `python3 route_v4.py prep drc0.json` | Drops dangling V3 stubs; lays the 1.0 mm PA_VCC run (B.Cu x 194.2 / y 87.4, below the edge band); the `HAND` escapes and vias (LR2021 SPI/DIO fan with a row of vias above the switches (`ROW_VIAS`), the MCU-end SPI/RST/IO1 escapes copied from V3, PA_TEMP's inward escape at pin 26, VPAX/VDCC caps, PA bias, TCXO, QPC1022 DC pins, detector RC caps, GND/+3V3 ties); EP ties; drops fence vias that crowd them; GND vias before routing (`PAD_VIAS`: one within 0.5 mm of every RF shunt, decoupling and probe GND pad, 0.3 mm on the LPF shunts; a 16-via ring round U502; the x 188 row between the PA input and output; two staggered rows of 0.6/0.3 vias at 1.2 mm pitch in each edge band; edge stitching every 2.5 mm round the RF half); no other net's via in the PA's B.Mask window or an edge band; three F.Cu and two B.Cu fiducials; locks all copper |
| 6. Close | DRC to `drc1.json`, then `python3 route_v4.py close drc1.json`; DRC to `drc2.json` and close again (KiCad's DRC can miss a connection while stale fills sit on the board) | `maze_v4`: routes every open connection, the long `FIRST` runs first, from a hand escape's via when there is one; a connection with no path rips up nearby routes, goes first and requeues them; plane pads get their own via; LR_VDCC and LR_VPAX route on In2 (its GND fill refills round them) and keep 1 mm from TCXO_OUT and LR_XTA on F.Cu; a connection still open after rip-up retries with In2 as a third layer, kept 1 mm clear of the U501, Y501, Y101 and Y102 courtyards on In2 unless it ends there; no signal via inside the PA's B.Mask opening or an edge band; +3V3 plane ties go to In3 |
| 7. Finish | `python3 route_v4.py finish` | Hides RF passive refs, places 1.0 mm references for the probe pads and RF ICs, connectors and filters clear of pads, silk and RF lines (LR2-11), renames the board text, merges same-net vias closer than the 0.5 mm hole rule, GND stitching over the RF section and in every GND fragment, refill |
| 7b. Stackup | `python3 v4_stackup.py` (plain python) | Re-applies the six-layer JLC06161H-7628 stackup, ENIG and filled, capped vias to the board setup (idempotent) |
| 8. Check | `kicad-cli pcb drc --format json --severity-all -o drc.json ../proves_radio_stick_V4.kicad_pcb` | |

**Thermal model.** `python3 v4_thermal.py` (plain python, numpy and scipy) is the six-layer finite-difference model of the PA heat path behind DECISIONS row 39: gap pad, edge bands, inner copper weight, PA position.

**Order notes for JLC.** `../jlcpcb/ORDER-NOTES.md` lists what the order must specify (stackup, finish, POFV, consigned parts, checks before ordering).
