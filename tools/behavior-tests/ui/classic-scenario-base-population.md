# Classic Scenario Editor base population

Two fresh runs of pinned classic `terran.exe` under Wine 11.20 record
20 checkpoints from a stock Gaian MY2101 landing. The first city Tour
and the editor activation match independent original captures.
[First city Tour](classic-city-production-locations.md),
[Scenario Editor and Edit Unit](classic-scenario-edit-unit.md),
[declared input](cases/classic-scenario-base-population.json),
[original observations](observations/smac-gog-classic-scenario-base-population.json).

On the Gaia's Landing Resource tab, **Edit Base** opens a menu of
14 commands and five separators. Escape closes it with the city at
population one. Reopening the menu and choosing **Increase Base
Population** immediately changes the city size badge to two and adds a
second citizen portrait. The Nutrients consumption column changes from
`002` to `004`. Closing the city exposes a size of two both above the
base on the map and in the selected tile's stack. Reopening the city
still shows two citizens.

Choosing **Decrease Base Population** reverses all three population
badges, removes the second portrait, and returns nutrient consumption
to `002`. The city still reads **Formers** as the current project and
displays the same eight empty queue rows throughout. Reopening after
the reversal shows one citizen. The Scout remains selected with one
move and no orders, the base and Scout occupy the same observed tile,
and no turn advances.

| Original element | Measured viewport bounds |
| --- | --- |
| Edit Base button, two sampled states | [718, 296, 842, 316] / [719, 297, 841, 315] |
| Edit Base menu | [488, 308, 781, 690] |
| Increase / Decrease Base Population | [488, 308, 781, 328] / [488, 328, 781, 348] |
| Painted plus / minus shortcuts | [761, 315, 769, 323] / [765, 340, 770, 342] |
| City base size badge | [465, 151, 477, 165] |
| Inhabitants frame / first portrait / second portrait | [266, 625, 759, 679] / [269, 628, 307, 676] / [317, 628, 355, 676] |
| Nutrient consumption digits | [487, 334, 506, 343] |
| Visible Formers project / production grid | [43, 643, 98, 652] / [18, 659, 126, 721] |
| Tile stack size badge | [146, 709, 158, 723] |

Bounds use half-open 1024×768 viewport pixels with a top-left origin.
The map size badge measures `[-7, -66, 5, -52]` relative to the top-left
of the actual base caption. The viewport height of both shifts with the
randomized landscape. Each run keeps its measured absolute bounds.
All 20 checkpoints compare city or map treasury against the starting
value. Five exposed map checkpoints also compare the selected tile and
the actual base caption and marker. Both runs in the exact record read
two minerals and four turns for Formers throughout. An earlier pair on
other stock landscapes read mineral intake 2→3→2 and the estimate
4→3→4. The original recorder keeps each run's precise values and bounds
beside its raw frames. Exact world coordinates and sampled animated
Scout portrait bounds also stay private. The trace
covers the population, citizens, nutrition, and active project for this
city. Minimum and maximum size, editing other bases, subsequent growth,
and save persistence remain unverified.
[Recorder](classic_scenario_base_population_original.py),
[evidence tests](../test_classic_scenario_base_population.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-base-population.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_base_population_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-base-population-raw' \
  --output /tmp/smac-gog-classic-scenario-base-population.json --timeout 510 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_base_population.py
```
