# Classic Scenario Editor Scout Objective

Two fresh pinned classic `terran.exe` runs under Wine 11.20 compare 30
checkpoints. The stock Gaian landing and the first four editor checkpoints
match the previous original Edit Unit capture.
[Prior Edit Unit evidence](classic-scenario-edit-unit.md),
[declared input](cases/classic-scenario-unit-objective.json),
[original observations](observations/smac-gog-classic-scenario-unit-objective.json).

On the Gaian MY2101 map, **Scenario → Edit Scenario Parameters** shows
Objectives Required for Victory and Objectives for Sudden Death Victory
at `9999`. Changing the first field to `2` and confirming OK makes
the original **Scenario Objectives** report available with `=`. It shows
two required for victory, `9999` for sudden death, and zero achieved.

The selected independent Scout Patrol starts with **Unit Counts as
Objective** clear. Marking it in **Edit Unit** and confirming OK raises
the report's achieved count to `1`. Reopening Edit Unit still shows the
box checked. Clearing it and confirming OK returns the count to `0`.
The selected Scout and Gaia's Landing stay in the same tile stack.
The Scout still has one move and no orders. Returning the victory
target to `9999` restores the complete starting Parameters form on
reopen, and pressing `=` leaves the map visible.

| Original element | Measured viewport bounds |
| --- | --- |
| Scenario Parameters title frame / fields frame | [190, 259, 834, 283] / [193, 290, 829, 460] |
| Victory target selection for 9999 / 2 | [457, 294, 489, 314] / [457, 294, 465, 314] |
| Parameters OK / Cancel | [196, 472, 508, 492] / [514, 472, 826, 492] |
| Edit Unit title frame / options frame | [146, 259, 877, 283] / [149, 290, 872, 450] |
| Objective checkbox / text row | [155, 294, 173, 312] / [176, 294, 869, 313] |
| Edit Unit OK / Cancel | [635, 462, 749, 482] / [755, 462, 869, 482] |
| Scenario Objectives title frame / body frame | [175, 259, 849, 283] / [175, 287, 849, 476] |
| Achieved text at 0 / 1 | [412, 433, 614, 448] / [412, 433, 612, 448] |
| Scenario Objectives OK | [181, 482, 841, 502] |
| Selected Scout HUD frame / tile stack selection | [8, 571, 136, 759] / [209, 707, 274, 755] |

The observation measures all seven Parameter labels and values, selections,
all seven Edit Unit flags and six buttons, and all four report lines and
its OK button. Bounds use half-open 1024×768 viewport pixels with a
top-left origin. Each run checks the unchanged original treasury at all
30 points, selected tile coordinates at 26, and tile and base caption
and marker bounds on 14 exposed maps. Per-run screenshots, exact world
coordinates and sampled animated Scout portrait bounds stay private.
The trace covers the live reported objective count and the reversible
editor change within MY2101. Victory evaluation, disbanding, the behavior
of other objectives, and save persistence remain unverified.
[Recorder](classic_scenario_unit_objective_original.py),
[evidence tests](../test_classic_scenario_unit_objective.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-unit-objective.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_unit_objective_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-unit-objective-raw' \
  --output /tmp/smac-gog-classic-scenario-unit-objective.json --timeout 525 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_unit_objective.py
```
