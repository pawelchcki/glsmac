# Classic Governor Colony Pod production permission

Two fresh original classic `terran.exe` runs under Wine 11.20 match
25 checkpoints in the stock Gaian MY2101 opening. Gaia's Landing
starts with **Governor may produce colony pods** checked. The first
six checkpoints match the previous Advanced Settings case,
including the original Base Operations report and all 19 option rows.
[Advanced Settings](classic-advanced-governor.md),
[declared input](cases/classic-governor-pod-eligibility.json),
[original observations](observations/smac-gog-classic-governor-pod-eligibility.json).

Clearing the checkbox and clicking **Cancel** preserves Formers and its
mineral stock. Reopening shows the permission checked. Clearing it
again and clicking **OK** commits the restriction. Formers and its
stock still stay in place. Clicking **Explore** in the city then
highlights Explore and changes production to Scout Patrol. The Base
Operations report independently shows Scout Patrol, and Advanced
Settings still shows Colony Pod production unchecked.

Checking the permission in the open settings leaves Scout Patrol in the
report until **OK**. Confirming changes the report to Colony Pod before
another city input. Reopening the settings confirms the checkbox is
checked. Reopening the city confirms Explore is still highlighted, the
Governor is active, and Colony Pod is in production.

| Original element | Measured viewport bounds |
| --- | --- |
| Advanced Settings | [13, 712, 236, 732] |
| Colony Pod checkbox / option row | [185, 504, 203, 522] / [206, 504, 839, 523] |
| Colony Pod permission label | [226, 508, 478, 523] |
| Settings OK / Cancel | [183, 606, 508, 626] / [514, 606, 839, 626] |
| Explore | [180, 73, 290, 91] |
| Report Formers / Scout Patrol / Colony Pod | [493, 74, 539, 83] / [492, 74, 561, 83] / [492, 74, 554, 85] |
| City Formers / Scout Patrol / Colony Pod | [43, 643, 98, 652] / [25, 643, 115, 652] / [32, 643, 108, 652] |

The report reads project costs of 20, 10, and 30 minerals,
respectively. Formers starts with 12 minerals in one run and 13 in the
other. Both runs read 11 minerals for Scout Patrol and again for Colony
Pod. The trace measures the setting and remaining checkboxes,
the report rows and controls, and the city production pane, priority
strip and inhabitants. Bounds use half-open 1024×768 viewport pixels
with top-left origin. Each run checks treasury at every checkpoint and
the selected tile and base anchor on five exposed maps. Exact tile
coordinates, detailed stock readbacks, forecasts and raw frames stay private.
The production changes occur within MY2101 at this one city. Other
cities, later turns, unit completion, and disk persistence remain open.
[City Governor controls](classic-city-governor.md),
[recorder](classic_governor_pod_eligibility_original.py),
[evidence tests](../test_classic_governor_pod_eligibility.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-governor-pod-eligibility.json \
  --command 'python3 tools/behavior-tests/ui/classic_governor_pod_eligibility_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-governor-pod-raw' \
  --output /tmp/smac-gog-classic-governor-pod-eligibility.json --timeout 510 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_governor_pod_eligibility.py
```
