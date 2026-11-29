# Classic Scenario Editor Create Unit and tile stack

Two fresh original classic `terran.exe` runs under Wine 11.20 match
the Gaian landing and 24 new checkpoints. The recorder uses the
installed original game with its stock faction data. Activating the
Scenario Editor enables **Create Unit…** with `Shift+F1`.
[Gaian landing](classic-landing-locations.md),
[declared case](cases/classic-scenario-create-unit.json),
[original observations](observations/smac-gog-classic-scenario-create-unit.json).

**Create Unit** opens with Colony Pod highlighted and 12 visible
designs. Clicking the scrollbar track exposes the last five rows,
starting with the overlapping Unity Rover. **All** restores the first
page and the Colony Pod highlight in this route. Both pages measure
16 distinct design labels and all five footer controls.

**Player** opens the original eight-row chooser with Aliens followed
by the seven playable factions. Gaians starts highlighted. Selecting
Hive and clicking Cancel returns to the design list. Reopening
restores Gaian focus, and OK confirms it. **Morale** exposes seven
options, with Disciplined highlighted at entry. Its OK returns to
the design list.

Selecting Formers and clicking **Cancel** leaves the map stack at
Gaia's Landing and the original Scout Patrol. Reopening starts again
on Colony Pod. Selecting Formers and clicking **OK** adds one Formers
card to the same selected tile and selects it immediately. The
original unit pane shows Formers at 0-1-1, home Gaia's Landing, one
remaining move, and No Orders. Selecting the Scout card restores the
original Scout status, while selecting Formers restores its status
and leaves both unit cards visible.

| Original element | Measured viewport bounds |
| --- | --- |
| Scenario menu Create Unit command | [140, 61, 427, 81] |
| Design chooser frame / list | [159, 230, 865, 540] / [168, 267, 854, 498] |
| Formers design row | [171, 289, 831, 305] |
| Design chooser OK / Cancel | [583, 510, 714, 530] / [720, 510, 851, 530] |
| Faction chooser frame / list | [200, 254, 823, 515] / [209, 291, 812, 473] |
| Faction chooser OK / Cancel | [213, 485, 508, 505] / [514, 485, 809, 505] |
| Morale chooser frame / OK | [340, 275, 683, 494] / [352, 464, 669, 484] |
| Unit pane / tile stack | [8, 571, 136, 759] / [139, 703, 764, 759] |
| Formers card / Scout card after placement | [208, 706, 275, 756] / [274, 706, 341, 756] |

The trace uses unscaled 1024×768 viewport pixels with a top-left
origin and exclusive right and bottom edges. Each run compares the
treasury at all checkpoints and reads the displayed tile coordinates
once the Scenario menu and activation warning have closed. It compares
the base caption, base marker and tile text geometry in the exposed
map views. The original starting landscape can shift
the absolute map positions. Those coordinates and captures stay
private alongside the repeated record. The case observes original
paint and never advances the turn. Hidden faction and unit fields,
Morale effects, other placement terrain, issuing orders, and save
persistence remain outside this route.
[Recorder](classic_scenario_create_unit_original.py),
[evidence tests](../test_classic_scenario_create_unit.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-create-unit.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_create_unit_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-create-unit-raw' \
  --output /tmp/smac-classic-scenario-create-unit.json --timeout 490 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_create_unit.py
```
