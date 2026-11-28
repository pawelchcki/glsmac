# Classic Explore & Expand Colony Pod production

This trace begins with a fresh replay of the original
[Explore & Expand launcher](classic-stock-scenario.md). The original
Turn Complete button opens an Operations Director warning because the
Rover can still move. OK with the default Cancel row leaves the original
opening map in 2112. Reopening, selecting **Yes, end the turn**, and
clicking OK advances the year to 2113. Repeating the control advances it
to 2114. Treasury reads 120, 121 and 122 at those checkpoints.

The original Sparta Command Resource panel estimates two turns for its
Colony Pod at the opening and one after the first turn. It paints 22 and
25 filled mineral cells. After the second turn the original map notice
announces the Colony Pod completion. The city shows two stationed units
and one citizen portrait in both the Support and Resource views. The
Governor keeps Colony Pod as the active project, with one filled mineral
cell and an estimate of 26 turns.
All eight waiting slots stay empty. The Rover remains at its opening
tile with its two displayed moves in each observed map view.

The trace measures the warning, focus, OK, campaign readouts, city marker,
Resource tab controls, mineral cells, citizen and stationed unit locations,
queue and production estimate at 1024×768. The stock scenario remained in
its original game runtime and the Colony Pod stayed in Sparta Command.

[Declared case](cases/classic-stock-scenario-turn.json) ·
[Original observations](observations/smac-gog-classic-stock-scenario-turn.json) ·
[Recorder](classic_stock_scenario_turn_original.py) ·
[Evidence tests](../test_classic_stock_scenario_turn.py)

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-stock-scenario-turn.json \
  --command 'python3 tools/behavior-tests/ui/classic_stock_scenario_turn_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-stock-turn-raw' \
  --output /tmp/smac-gog-classic-stock-scenario-turn.json --timeout 500 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_stock_scenario_turn.py
```
