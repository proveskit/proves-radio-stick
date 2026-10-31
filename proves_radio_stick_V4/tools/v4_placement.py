"""RF section placement for the V4 board: ref -> (x mm, y mm, rotation deg, side).

Follows the floorplan of reviews/review-sch-layout-r1.md section 3 on the 94.5 mm
board (left edge x 151.1). All RF parts sit on F.Cu. Two-pad parts: rot 0 puts
pad 1 on the left, 180 on the right, 90 at the bottom, 270 at the top.

The RF loop: U501 RFO -> TX match (folded up into the top band, then down to the
PA input) -> U502 -> U-fold with C525 -> C526 -> coupler U504 -> switch U507 ->
ANT up x 168 -> LPF along y 88.61 -> J2. RX: U507 -> column x 162.3 (SAW, LNA)
-> lane y 108 -> rise x 198.6 -> U501 RFI. rf_lines.py draws the copper and
reads the same anchors from here.
"""

TX_Y = 94.5        # TX row
FOLD_Y = 88.3      # top of the TX-match fold
LPF_Y = 88.61      # J2 centre pin height
RX_X = 162.3       # RX column
LANE_Y = 108.0     # RX lane
RISE_X = 198.6     # RX rise to U501 RFI

PLACE = {
    # ---- parts that move with the left edge (-13.90 mm) ----
    'J2':   (155.30, 88.61, 0, 'F'),
    'H3':   (154.10, 100.75, 0, 'F'),
    'H1':   (154.10, 112.00, 0, 'F'),
    'L2':   (160.32, 87.40, 90, 'F'),      # ESD shunt at the J2 pin, above the line

    # ---- A: LR2021 core ----
    'U501': (205.60, 95.00, 90, 'F'),      # RF pins face left, SPI on top
    'L501': (211.00, 93.75, 270, 'F'),     # SIMO, pad 1 (LXA) up, 2.1 mm from the LX pins (R1)
    # SPI/DIO 470R series, two staggered rows above the top pins (R22)
    'R502': (203.25, 90.60, 270, 'F'),     # NSS
    'R504': (204.50, 90.60, 270, 'F'),     # MOSI
    'R506': (205.75, 90.60, 270, 'F'),     # NRESET
    'R509': (207.00, 90.60, 270, 'F'),     # DIO6
    'R503': (203.875, 88.60, 270, 'F'),    # SCK
    'R505': (205.125, 88.60, 270, 'F'),    # MISO
    'R508': (206.375, 88.60, 270, 'F'),    # DIO5
    'R507': (202.60, 88.60, 270, 'F'),     # BUSY
    # VBAT (pin 17)
    'C501': (208.05, 90.85, 90, 'F'),
    'C502': (209.15, 91.00, 90, 'F'),
    'FB501': (210.25, 91.00, 90, 'F'),
    # VDCC1 / VPAX1 (pins 12/13, right side) and their beads
    # B.Cu under the pin ends, GND pad west and strapped to U501's B.Cu EP pad (LR-01b)
    'C506': (208.95, 94.75, 180, 'B'),   # VPAX1, via (210.10, 94.85) at its east pad
    'C504': (208.95, 96.00, 180, 'B'),   # VDCC1, via (209.40, 95.45) at its east pad
    'FB503': (211.70, 96.40, 90, 'F'),
    'FB502': (211.70, 98.50, 90, 'F'),
    # VDCC (pin 26) and VPAX (pin 2) caps on B.Cu next to their pins
    'C503': (202.10, 92.70, 90, 'B'),
    'C505': (204.35, 99.20, 270, 'B'),    # VPAX pad up, under the pin 2 via
    # VR_PA: L502 choke perpendicular to RFO, 47 pF pair at its cold end, 1 nF at pin 1
    'L502': (201.55, 93.50, 270, 'F'),
    'C507': (200.15, 92.90, 180, 'F'),
    'C508': (200.15, 91.80, 180, 'F'),
    'C509': (204.00, 99.20, 270, 'F'),    # left of the pin 2 column, so VPAX can drop a via

    # ---- B: TCXO ----
    'Y501': (208.60, 102.60, 90, 'F'),     # OUT pad (208.05, 101.9)
    'R501': (205.80, 99.90, 90, 'F'),      # XTA -> R501 -> OUT
    'FB504': (207.00, 100.05, 270, 'F'),
    'C510': (206.30, 103.30, 180, 'F'),

    # ---- C: TX match, folded: row y 94.5 -> up x 197.0 -> top y 88.3 -> down x 191.65 ----
    'L503': (200.05, TX_Y, 180, 'F'),
    'C512': (198.10, TX_Y, 180, 'F'),
    'C513': (197.00, 96.00, 270, 'F'),     # TXM2 shunt, below the corner
    'L504': (197.00, 92.60, 90, 'F'),      # TXM2 -> TXM3, going up
    'C514': (195.90, 92.60, 90, 'F'),      # parallel to L504
    'C515': (198.10, 91.30, 90, 'F'),      # TXM3 shunt
    'L505': (197.00, 90.60, 90, 'F'),      # TXM3 -> LR_TX_OUT
    # Probe pads: pad 1 on the line, GND pad 2 2.0 mm away on the pour beside it.
    'TP501': (197.00, FOLD_Y, 90, 'F'),    # LR_TX_OUT probe at the tee, GND pad up
    'C516': (198.30, 86.85, 90, 'F'),      # DNP shunt, off the R510 branch (TP501's GND pad sits above the tee)
    'R510': (199.35, FOLD_Y, 0, 'F'),      # pad shunt (clear of TP501's GND pad)
    'R511': (194.98, FOLD_Y, 180, 'F'),    # pad series
    'R512': (194.47, 86.25, 90, 'F'),      # pad shunt

    # ---- D1: PA input ----
    'C517': (193.00, FOLD_Y, 180, 'F'),
    'C518': (190.00, FOLD_Y, 180, 'F'),    # DNP shunt at the corner
    'L506': (191.65, 90.35, 270, 'F'),     # 0R, going down
    'TP502': (191.65, 92.95, 0, 'F'),      # GND pad right
    'C519': (192.90, 94.60, 0, 'F'),       # DNP shunt
    'C520': (191.40, 96.55, 270, 'F'),     # Vbias pin 1 decoupling

    # ---- D2: PA ----
    'U502': (188.00, 94.75, 180, 'F'),     # RFin 4/5 right, RFout 14-16 left, centre y 94.5

    # ---- D3: collector feed, top band ----
    'L507': (184.00, 92.00, 270, 'F'),     # hot end on the output line
    'C524': (184.00, 89.45, 0, 'F'),       # 100 pF nearest, then outward
    'C521': (184.00, 88.35, 0, 'F'),
    'C522': (184.00, 87.25, 0, 'F'),
    'C523': (184.30, 85.70, 0, 'F'),       # 10 uF 0805
    'C529': (186.20, 88.35, 270, 'B'),     # 22 uF 0805 (LS-13), PA_VCC pad up on the B.Cu y 87.4 run, below the edge band

    # ---- D4: PA bias and temperature ----
    'R515': (186.00, 98.30, 0, 'F'),
    'R514': (189.20, 98.30, 0, 'F'),
    'RT501': (184.60, 100.10, 0, 'F'),
    'R545': (187.00, 100.10, 0, 'F'),

    # ---- D5/D6: PA output U-fold, C525 at 10 mm, C526/TP503/C527 ----
    'C525': (179.90, 99.90, 270, 'F'),
    'C526': (178.40, TX_Y, 180, 'F'),
    'TP503': (176.00, TX_Y, 90, 'F'),      # GND pad up
    'C527': (176.00, 96.60, 270, 'F'),     # DNP shunt

    # ---- E1: coupler (pin 1 in at y 94.5, pin 4 out at y 92.52) ----
    'U504': (172.00, 93.51, 180, 'F'),
    # E2: REV detector, top band
    'R521': (174.60, 91.00, 0, 'F'),
    'R522': (173.03, 89.40, 90, 'F'),
    'R523': (174.60, 88.90, 0, 'F'),
    'C534': (173.03, 87.30, 90, 'F'),
    'R524': (174.50, 85.60, 90, 'F'),
    'U506': (176.60, 86.20, 180, 'F'),     # RF in pin 6 at (175.76, 86.85)
    'C537': (179.80, 85.55, 0, 'F'),
    'C536': (179.80, 86.65, 0, 'F'),
    'R525': (179.80, 87.75, 0, 'F'),
    # E3/E4: FWD detector, inside the loop
    'R516': (172.50, 96.00, 0, 'F'),
    'R517': (170.98, 96.90, 270, 'F'),
    'R518': (172.50, 97.90, 0, 'F'),
    'C530': (170.98, 98.90, 270, 'F'),
    'R519': (169.45, 100.20, 180, 'F'),
    'U505': (172.00, 101.60, 90, 'F'),     # RF in pin 6 at the top-left
    'C532': (174.20, 100.40, 0, 'F'),
    'C533': (174.20, 101.50, 0, 'F'),
    'R520': (174.20, 102.60, 0, 'F'),

    # ---- F: switch, its pin caps, LPF ----
    'U507': (168.00, TX_Y, -90, 'F'),      # ANT up, TX (8) right, RX (4) left
    'C538': (169.00, 96.00, 0, 'F'),       # VDD pin 7
    'C540': (167.90, 97.30, 0, 'F'),       # EN
    'C539': (166.35, 96.40, 270, 'F'),     # CTRL
    'TP504': (168.00, 90.60, 0, 'F'),      # on the ANT drop, GND pad right
    'C541': (167.00, 92.60, 180, 'F'),
    'L508': (166.62, LPF_Y, 180, 'F'),
    'C542': (164.60, 90.35, 270, 'F'),
    'L509': (162.65, LPF_Y, 180, 'F'),     # 1.52 mm pad gap to L508 (R18); L2's courtyard stops it moving west
    'C543': (160.32, 90.35, 270, 'F'),

    # ---- G1: RX column ----
    'FL501': (RX_X, 98.90, -90, 'F'),
    'C544': (RX_X, 102.15, 270, 'F'),
    'U508': (162.05, 104.55, -90, 'F'),    # LNA in pin 2 / out pin 7 on x 162.3
    'L510': (164.90, 106.15, 180, 'F'),    # bias choke, perpendicular to the line
    'C545': (166.95, 106.15, 270, 'F'),
    'C546': (168.00, 106.15, 270, 'F'),
    'C547': (RX_X, 107.00, 270, 'F'),
    'R531': (158.40, 105.40, 90, 'F'),
    'R532': (158.40, 107.40, 90, 'F'),
    'TP505': (164.60, LANE_Y, 270, 'F'),   # GND pad down
    # G2: RX lane
    'FL502': (178.50, 105.25, 0, 'F'),     # DNP spare SAW above the lane
    'R533': (178.50, LANE_Y, 0, 'F'),      # 0R on the lane
    'R534': (180.00, 109.30, 270, 'F'),
    'R535': (181.50, LANE_Y, 0, 'F'),
    'R536': (183.00, 109.30, 270, 'F'),
    # G3: RX rise
    'TP506': (RISE_X, 102.00, 180, 'F'),   # GND pad left
    'C548': (RISE_X, 97.60, 90, 'F'),
    'C549': (199.80, 96.55, 270, 'F'),
    'L511': (201.53, 95.55, 0, 'F'),       # 0.44 mm from the RFI pin tip

    # ---- I: 2.4 GHz port ----
    'L512': (202.55, 98.65, 180, 'F'),     # HF choke, pad 1 at VR_PA pin 1
    'L513': (202.35, 100.20, 270, 'F'),
    'C560': (202.35, 102.15, 270, 'F'),
    'C561': (203.85, 102.40, 0, 'F'),
    'L514': (202.35, 104.10, 270, 'F'),
    'C562': (203.40, 104.10, 270, 'F'),
    'L515': (201.15, 97.70, 270, 'F'),
    'C563': (199.85, 99.20, 180, 'F'),     # DNP
    'C564': (201.15, 103.80, 270, 'F'),
    'C565': (200.85, 105.30, 180, 'F'),
    'L516': (202.35, 106.10, 270, 'F'),
    'C566': (203.85, 106.50, 0, 'F'),
    'L517': (200.85, 106.50, 180, 'F'),    # DNP
    'J501': (204.00, 109.60, 0, 'F'),

    # ---- H: TX gate, time-out, switch dividers, Q501 (bottom band) ----
    'Q501': (159.60, 113.80, 0, 'F'),
    'R526': (163.00, 112.00, 0, 'F'),
    'R527': (163.00, 115.60, 0, 'F'),
    'R528': (165.20, 112.00, 0, 'F'),
    'R529': (165.20, 115.60, 0, 'F'),
    'R538': (167.60, 112.00, 0, 'F'),
    'R537': (167.60, 115.60, 0, 'F'),
    'TP508': (167.60, 113.80, 0, 'F'),
    'U509': (170.60, 113.80, 0, 'F'),
    'C550': (170.60, 112.00, 0, 'F'),
    'U511': (174.00, 113.80, 0, 'F'),
    'C553': (174.00, 112.00, 0, 'F'),
    'R546': (174.00, 115.60, 0, 'F'),
    'U510': (177.40, 113.80, 0, 'F'),
    'C552': (177.40, 112.00, 0, 'F'),
    'R541': (180.00, 112.00, 0, 'F'),
    'R542': (180.00, 113.40, 0, 'F'),
    'R544': (182.20, 112.00, 0, 'F'),
    'R539': (182.20, 113.40, 0, 'F'),
    'D501': (185.50, 113.80, 0, 'F'),
    'R540': (185.50, 112.00, 0, 'F'),
    'R543': (185.50, 115.60, 0, 'F'),
    'C551': (189.50, 113.80, 0, 'F'),
    # ---- U: PA supply switch ----
    'U503': (197.90, 113.80, 180, 'F'),    # PA_VCC pins 5/6 face left, toward x 194.2
    'C528': (200.90, 115.20, 0, 'F'),
    'TP507': (193.50, 113.80, 0, 'F'),

    # ---- outside the RF section ----
    'R14':  (210.60, 88.80, 90, 'B'),      # LS-10: off U501's B.Cu EP
    'R15':  (211.70, 88.80, 90, 'B'),
    'C531': (229.40, 101.25, 180, 'B'),    # LS-12: ADC RC cap under PD11 (pin 58)
    'C535': (229.40, 100.30, 180, 'B'),    # under PD12 (pin 59)
}
