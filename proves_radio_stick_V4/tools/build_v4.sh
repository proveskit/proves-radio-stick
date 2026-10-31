#!/usr/bin/env bash
# Rebuild the V4 board from the committed V3-derived copy: steps 2-9 of the
# README's "V4 board tools" table, in order. Usage, from proves_radio_stick_V4/tools/:
#   ./build_v4.sh <netlist.xml> [workdir]
# Set RUN to a wrapper that provides KiCad 10 python and kicad-cli (for example a docker
# shim); leave it empty when they are on PATH. The DRC JSON files land in workdir.
set -euo pipefail
NET=${1:?netlist xml from kicad-cli sch export netlist --format kicadxml}
W=${2:-/tmp/v4-build}
RUN=${RUN:-}
cd "$(dirname "$0")"
mkdir -p "$W"
drc() { (cd .. && $RUN kicad-cli pcb drc --format json --severity-all -o "$W/$1" proves_radio_stick_V4.kicad_pcb >/dev/null); }

git checkout "${BASE:-ecaecd0}" -- ../proves_radio_stick_V4.kicad_pcb   # the V3-derived board before routing
$RUN python3 sync_v4_pcb.py "$NET"
python3 v4_stackup.py          # six copper layers before the pcbnew steps use In3/In4
$RUN python3 rf_lines.py
$RUN python3 v4_zones.py
drc drc0.json
$RUN python3 route_v4.py prep "$W/drc0.json"
cp ../proves_radio_stick_V4.kicad_pcb "$W/after_prep.kicad_pcb"
drc drc1.json
$RUN python3 route_v4.py close "$W/drc1.json"
# KiCad's DRC can leave a connection off the unconnected list while stale fills sit on the board
# (seen once for RF1_RST); a second pass closes whatever the refilled board still lists.
drc drc2.json
$RUN python3 route_v4.py close "$W/drc2.json"
cp ../proves_radio_stick_V4.kicad_pcb "$W/after_close.kicad_pcb"
$RUN python3 route_v4.py finish
python3 v4_stackup.py
# The last close pass can leave a rip-up stub behind (an out-and-back pair needs two passes).
for k in 1 2 3 4; do
  drc "drc_tidy$k.json"
  $RUN python3 route_v4.py tidy "$W/drc_tidy$k.json" | grep 'dropped dangling 0' >/dev/null && break
done
drc drc.json
python3 - "$W/drc.json" <<'PY'
import collections, json, sys
d = json.load(open(sys.argv[1]))
c = collections.Counter(v['type'] for v in d['violations'] if v['severity'] == 'error')
print('errors', dict(c), 'unconnected', len(d['unconnected_items']))
PY
