# Classic Explore & Expand scenario launcher

The original title screen opens four Scenario choices. **Play Scenario**
opens the Load selector with `..` focused. Cancel returns to the title
screen with Scenario focused. Reopening gives the same selector. The
stock scenario directory displays ten folders, including `1Explore`.
The selected `Explore.SC` row and its filename field remain visible
until confirmation. The capture retains both measured filename paint
phases for `1Explore` and `Explore.SC`.

Confirming the shipped `Explore.SC` opens the original **Explore & Expand**
briefing. The story text positions are measured. After OK, the original
map opens in Mission Year 2112 with 120 energy. Sparta Command shows a
Colony Pod project. The selected unit on tile `(24,24)` has two moves,
No Orders and Sparta Command as its home.

Both the `=` key and **HQ → Review Scenario Objectives** open the same
original review panel. The displayed tasks concern local Mind Worms and
founding a base with a Colony Pod. The panel displays four objectives for
victory, four for sudden-death victory and one already achieved. The
original OK dismisses a keyboard-opened panel directly to the map. It
returns the HQ route to the root gameplay menu, and Menu restores
the same observed map and HUD. The case stays in Mission Year 2112.

The record retains half-open 1024×768 viewport rectangles for the title
plates, file selector rows and icons, filename field, briefing and
review panels, line glyphs, buttons, map HUD, base caption and menus.
The original executable and shipped scenario are fingerprinted.
The evidence contains observed labels and geometry. The original scenario
file, story prose and screenshots stay in the capture environment.

[Declared case](cases/classic-stock-scenario.json) ·
[Original observation](observations/smac-gog-classic-stock-scenario.json) ·
[Recorder](classic_stock_scenario_original.py) ·
[Evidence tests](../test_classic_stock_scenario.py)

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-stock-scenario.json \
  --command 'python3 tools/behavior-tests/ui/classic_stock_scenario_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-stock-scenario-raw' \
  --output /tmp/smac-gog-classic-stock-scenario.json --timeout 450 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_stock_scenario.py
```
