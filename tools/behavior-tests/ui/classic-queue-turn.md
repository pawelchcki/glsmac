# Classic production queue promotion after a Scout completes

Two fresh original classic `terran.exe` runs under Wine 11.20 match
all 40 checkpoints. Each follows the recorded Governor-off Scout
Patrol setup through its first 25 checkpoints. The Scenario Editor sets stored
minerals to 11 through **Edit Minerals** and is deactivated before
queue input and the ordinary turn. Gaia’s Landing starts the turn in
MY2101 with one stationed Scout, Scout Patrol in production at
`(11/10)` minerals, and the Governor off. The original picker inserts
Colony Pod and then Formers into the waiting queue.
[Scout production threshold fixture](classic-city-governor-turn.md),
[declared input](cases/classic-queue-turn.json),
[original observations](observations/smac-gog-classic-queue-turn.json).

**Turn Complete** opens the original unmoved-units warning. Selecting
Yes and confirming advances to MY2102. The completion line reads
**Gaia’s Landing builds Scout Patrol. 2 items left in production
queue.** The map stack gains a second Scout. The city shows two
stationed Scouts and one supported Scout.

Colony Pod becomes the active project. Formers moves from waiting row
2 to row 1, with rows 2 through 8 empty. Both Resource and Support
show the same queue and project, and the Governor stays off. Both
city views show the first two mineral cells filled in the 30-cell
Colony Pod grid. Base Operations reads `(2/30)` for the new project.
The run checks the city forecast against the report before closing
back to the same map tile.

| Original element | Measured viewport bounds |
| --- | --- |
| Queue / Insert | [143, 574, 238, 594] / [512, 505, 612, 525] |
| Ready Scout mineral readout | [730, 74, 767, 85] |
| Turn Complete / confirmation OK | [783, 572, 1016, 595] / [272, 392, 749, 412] |
| Scout completion / queue-count text | [294, 589, 484, 599] / [489, 589, 662, 599] |
| Map Scout flags | [216, 713, 232, 736] / [282, 713, 298, 736] |
| City Scout flags | [252, 711, 268, 734] / [313, 711, 329, 734] |
| Formers label after promotion | [149, 601, 207, 610] |
| Colony Pod mineral readout | [730, 74, 760, 85] |
| Filled Colony Pod cells 1 / 2 | [18, 660, 27, 679] / [29, 660, 38, 679] |

The record preserves the original two-item completion message and the
subsequent one-row waiting list. It measures the picker, queue rows,
warning, notification, mineral cells, roster and report in half-open
1024×768 viewport pixels. Each run checks the selected tile, base
anchor and visible pre-turn treasury. The raw terrain, exact tile
coordinates, sampled support sprite and numeric forecasts stay private.
This case covers one owned city, one unit completion and the starting
mineral stock of its successor. Other rates of production, overflow
thresholds, facility completion and later turns remain open.
[Queue template case](classic-queue-template.md),
[Original recorder](classic_queue_turn_original.py),
[evidence tests](../test_classic_queue_turn.py).

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-queue-turn.json \
  --command 'python3 tools/behavior-tests/ui/classic_queue_turn_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-queue-turn-raw' \
  --output /tmp/smac-gog-classic-queue-turn.json --timeout 570 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_queue_turn.py
```
