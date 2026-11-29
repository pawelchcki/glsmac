# Classic Advanced Governor Settings by base and Select All

Two fresh original classic `terran.exe` runs under Wine 11.20 match
35 checkpoints. Both start from the recorded stock Gaian opening in
MY2101. The original Scenario Editor places a Gaian Colony Pod on nearby dry
land. The editor is then deactivated. With its original moves
available, the Pod uses ordinary **Build Base**, replaces the original
suggested name with **Test Grove**, and produces the original founding notice and city
view. Gaian Base Operations independently shows Gaia's Landing with
Formers and Test Grove with Scout Patrol.
[Advanced Governor Settings](classic-advanced-governor.md),
[declared input](cases/classic-governor-base-scope.json),
[original observations](observations/smac-gog-classic-governor-base-scope.json).

Clicking the Test Grove row selects that base. Advanced Settings names
Test Grove. Clearing **Governor is active** and confirming displays
**Governor Off** on Test Grove while Gaia's Landing stays active.
Clicking **Select All** highlights both rows. The next Advanced
Settings dialog names Gaia's Landing and opens with the checkbox
checked. Confirming it off displays **Governor Off** on both rows.

With both rows selected, one confirmation with the checkbox on clears
both **Governor Off** statuses in MY2101. Gaia's Landing keeps
Formers. Test Grove keeps Scout Patrol in both accepted captures.
It switched to Colony Pod in earlier original pilots. The recorder
preserves the rendered project, cost, and bounds privately for each
run and checks that the original report and city agree after reopening.
Clicking an individual row returns focus to that base. Independently reopening Advanced Settings
for each base shows the checked box. The ordinary city arrows switch
from Gaia's Landing to Test Grove and back, and both city views show
their active Governor and respective projects. Reopening the report
preserves those readbacks.

| Original element | Measured viewport bounds |
| --- | --- |
| Gaia's Landing / Test Grove row names | [240, 65, 330, 74] / [240, 107, 312, 116] |
| Gaia's Landing / Test Grove individually selected row edges | [193, 59, 831, 99] / [193, 101, 831, 141] |
| Select All / Advanced Settings | [13, 602, 236, 622] / [13, 712, 236, 732] |
| Gaia's Landing / Test Grove settings title | [358, 146, 658, 156] / [371, 146, 648, 156] |
| Governor is active checkbox | [185, 174, 203, 192] |
| Settings OK / Cancel | [183, 606, 508, 626] / [514, 606, 839, 626] |
| Governor Off on Gaia's Landing / Test Grove | [260, 85, 332, 94] / [260, 127, 332, 136] |
| Typed Test Grove glyphs | [323, 298, 398, 310] |
| Previous / next city arrow | [270, 585, 288, 618] / [737, 585, 755, 618] |

The original generated landscape varies. The fixture inspects the
terrain under the original View cursor and tries the declared near-base
plots in order, skipping ocean and visible Xenofungus. The recorder verifies the selected land plot against
the visible tile coordinates and then checks the ready Pod at that
same plot. It measures the Pod on the original map and clicks its
sprite before the Build Base input. The recorder reads both mineral
stocks whenever the full report is visible and checks them against
that run's opening report. Plot coordinates, terrain and sprite bounds,
generated names, mineral stocks, forecasts, and raw screenshots stay private. The trace also checks readable treasury values against the
opening. Bounds are half-open 1024×768 viewport pixels from the top
left. A modal can cover parts of the report rows, so its readback
includes the exposed selection edges and glyphs. The name draft
measures the typed glyphs separately from the blinking caret.
[Base Operations](classic-base-operations.md),
[recorder](classic_governor_base_scope_original.py),
[evidence tests](../test_classic_governor_base_scope.py).

The fixture covers two local bases in their founding year. Ordinary
turns, completion of the new project, other factions and disk
persistence remain open.

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-governor-base-scope.json \
  --command 'python3 tools/behavior-tests/ui/classic_governor_base_scope_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-governor-scope-raw' \
  --output /tmp/smac-gog-classic-governor-base-scope.json --timeout 540 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_governor_base_scope.py
```
