# Classic Scenario Editor Recycling Tanks

Two fresh runs of pinned classic `terran.exe` under Wine 11.20 match
25 checkpoints and the prior original stock Gaian city opening and editor
activation.
[Prior base editor trace](classic-scenario-base-population.md),
[declared input](cases/classic-scenario-base-facilities.json),
[original observations](observations/smac-gog-classic-scenario-base-facilities.json).

On Gaia's Landing's Resource tab, **Edit Base → Edit Base Facilities**
opens **Edit Facilities (Gaia's Landing)** with Headquarters focused
and listed in the visible city Facilities pane. Recycling Tanks is
visible as **Not Available**.
Selecting its row changes focus. Clicking **Toggle** changes its status
to **Present** and immediately adds Recycling Tanks below Headquarters
in the city's visible Base Facilities pane.

After **Done**, the Resource rows still show their starting intake.
Closing and reopening the city exposes one additional nutrient, mineral,
and energy in the respective intake columns. Reopening the editor
still shows Recycling Tanks Present. Selecting the row and clicking
Toggle again removes it from the visible Facilities pane immediately and
restores **Not Available** in the editor.

After Done, the Resource rows still show the increased values. Closing
and reopening the city returns all three intake columns to their starting
values. A final editor reread shows Headquarters Present and Recycling
Tanks Not Available. The city keeps one citizen, Formers as its current
project, and 12 filled mineral cells throughout the observed route.
All visible year readbacks stay at MY2101.

The two openings start with three and four nutrients respectively.
Both read two minerals and three energy at baseline, three minerals
and four energy after the installed city reopens, and their original
values after removal and reopen. The captured Formers estimate reads
four turns without the facility and three after reopening with it.

| Original element | Measured viewport bounds |
| --- | --- |
| Edit Base Facilities menu row | [488, 508, 781, 528] |
| Facility editor title / list frames | [120, 236, 904, 260] / [123, 267, 899, 498] |
| Recycling Tanks row | [126, 308, 876, 324] |
| Not Available / Present in the Recycling Tanks row | [784, 310, 873, 322] / [805, 310, 872, 322] |
| Scrollbar up / track / thumb / down | [878, 274, 894, 288] / [876, 290, 895, 476] / [877, 292, 895, 310] / [878, 477, 894, 490] |
| Opening Edit Base tooltip | [654, 282, 905, 296] |
| Toggle / Done | [126, 510, 508, 530] / [514, 510, 896, 530] |
| City Facilities title / Headquarters / Recycling Tanks | [721, 106, 834, 116] / [720, 126, 794, 137] / [720, 140, 808, 151] |
| Nutrients / Minerals / Energy labels | [348, 334, 411, 343] / [351, 355, 409, 364] / [357, 376, 401, 385] |

The trace measures every row and both buttons on the first visible
inventory page, the scrollbar, city Resource labels and populated
Facilities rows, and all 20 production cells. Bounds use half-open
1024×768 viewport pixels with a top-left origin. The opening tooltip
partially covers the first two statuses and scrollbar. The later
unobstructed inventory shows both statuses and the full controls. The
recorder checks treasury at 18 exposed checkpoints and the selected
tile and base anchor at five map checkpoints. The modal covers the
treasury and year fields.
Absolute resource intakes and their measured digits, exact world
coordinates, and raw frames stay in private artifacts. Public intake
values represent changes from each run's own original starting city.
Other inventory pages, other refresh inputs, later turns, ordinary
construction eligibility, and save persistence remain unverified.
[Recorder](classic_scenario_base_facilities_original.py),
[evidence tests](../test_classic_scenario_base_facilities.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-base-facilities.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_base_facilities_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-base-facilities-raw' \
  --output /tmp/smac-gog-classic-scenario-base-facilities.json --timeout 510 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_base_facilities.py
```
