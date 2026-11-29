# Classic Scenario Editor accumulated minerals

Two fresh runs of pinned classic `terran.exe` under Wine 11.20 match
30 checkpoints and the prior stock Gaian landing, city Tour, and
editor activation. Every edit and readback occurs in MY2101.
[Prior city editor trace](classic-scenario-base-population.md),
[declared input](cases/classic-scenario-base-minerals.json),
[original observations](observations/smac-gog-classic-scenario-base-minerals.json).

On Gaia's Landing's Resource tab, **Edit Base → Edit Minerals** opens
**Set Minerals Accumulated** with `12` selected. Drafting `19` leaves
the city's grid at 12 filled cells. Cancel closes the dialog, and
reopening still reads `12`.

Confirming a fresh `19` draft with OK fills 19 cells and gives Formers
a one-turn city estimate. Reopening the editor reads `19`. Closing the
city and opening Gaian Base Operations independently reads `(19/20)`
and one turn on the Formers row. The project and queue persist across
the city reopen.

Confirming `12` restores the original 12 filled cells and the original
estimate for that opening. Reopening the editor reads `12`, and the
Base Operations report reads `(12/20)`. In each run the city and report
forecasts agree after both confirmations. Gaia's Landing keeps one
citizen, the same measured mineral intake, and the same Formers project.
Treasury and the selected map tile stay fixed.

Both captured openings read two minerals per turn. Their Formers
estimates read four turns at 12 minerals, one turn at 19 minerals,
and four turns after restoring 12. The replay checks each opening's
own starting estimate on reversal.

| Original element | Measured viewport bounds |
| --- | --- |
| Edit Base menu / Edit Minerals row | [488, 308, 781, 690] / [488, 568, 781, 588] |
| Minerals dialog title / field frames | [175, 335, 849, 359] / [178, 366, 843, 398] |
| Minerals label / displayed digits / selection | [185, 374, 245, 386] / [253, 374, 267, 386] / [252, 370, 268, 390] |
| Minerals OK / Cancel | [181, 410, 508, 430] / [514, 410, 841, 430] |
| City production grid / one-turn estimate | [18, 659, 126, 721] / [43, 729, 100, 738] |
| Base Operations project stock / one-turn numeral | [730, 74, 767, 85] / [820, 74, 825, 83] |

The observation measures both dialog controls, its field and selection,
all 20 production cells, the city controls and panes, and the report's
tabs, row, panels and controls. Bounds use the half-open 1024×768
viewport with top-left origin, with the existing caption-relative map
badge measurement. Each run checks treasury at all 30 points and
tile and base anchor at six exposed map points. Exact world positions,
sampled animated portrait and locator paint, and the landscape-dependent
starting mineral intake and estimate remain in private readbacks.
The trace covers the active city and its visible report row. Hidden
players, turn advance, project completion from edited stock, stock
limits, and save persistence remain unverified.
[Base Operations trace](classic-base-operations.md),
[Recorder](classic_scenario_base_minerals_original.py),
[evidence tests](../test_classic_scenario_base_minerals.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-base-minerals.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_base_minerals_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-base-minerals-raw' \
  --output /tmp/smac-gog-classic-scenario-base-minerals.json --timeout 510 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_base_minerals.py
```
