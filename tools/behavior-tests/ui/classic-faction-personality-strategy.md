# Classic Scenario Editor faction Personality and Strategy

Two fresh original classic `terran.exe` runs under Wine 11.20 match the
Gaian landing and 33 new checkpoints at MY2101. The Scenario menu
shows both commands disabled until the Scenario Editor activation
warning is accepted. Each editor opens its own chooser with all seven
factions and Gaians selected. Selecting Hive and clicking OK opens the
corresponding editor for Chairman Yang. [Gaian landing](classic-landing-locations.md),
[case](cases/classic-faction-personality-strategy.json),
[original evidence](observations/smac-gog-classic-faction-personality-strategy.json).

The Personality panel shows 11 checkboxes. **Build**, **Conquer**, and
**Especially aggressive** are checked at baseline. Clicking **Explore**
checks that row. Cancel closes the dialog and Explore is clear when
the dialog is reopened. Checking Explore and clicking OK retains the
check on reopen. Unchecking Explore and clicking OK restores the three
baseline checks on a further reopen.

The Strategy panel shows 13 checkboxes, all clear at baseline.
**Lots of Terraformers** follows the same cycle. Cancel discards the
check, OK retains it, and unchecking it and choosing OK restores the
clear list. The other markers hold their original values throughout
each edit. Closing both editors returns to the original map with the
Scout Patrol showing No Orders.

| Original element | Measured viewport bounds |
| --- | --- |
| Scenario menu Edit Faction Personality | [140, 441, 427, 461] |
| Scenario menu Edit Faction Strategy | [140, 461, 427, 481] |
| Faction chooser frame / list frame | [200, 265, 823, 504] / [209, 302, 812, 462] |
| Faction chooser OK / Cancel | [213, 474, 508, 494] / [514, 474, 809, 494] |
| Personality frame / list frame | [202, 193, 821, 531] / [209, 228, 812, 476] |
| Personality Explore unchecked marker | [215, 232, 233, 249] |
| Strategy frame / list frame | [202, 149, 821, 531] / [209, 184, 812, 476] |
| Strategy Lots of Terraformers unchecked marker | [215, 364, 233, 381] |
| Personality and Strategy OK / Cancel | [213, 488, 508, 508] / [514, 488, 809, 508] |

The trace includes the chooser rows, focus, section frames, and
every option label, checkbox, and footer action in both editors.
Coordinates are unscaled 1024×768 viewport pixels with a top-left
origin and exclusive right and bottom edges. Each repetition compares
the exposed treasury and selected-tile readouts with that run's
opening values. Reopening verifies the configuration within the
same session. Save durability, other faction configurations, and
AI behavior following the edits remain outside this route.
[Recorder](classic_faction_personality_strategy_original.py),
[evidence tests](../test_classic_faction_personality_strategy.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-faction-personality-strategy.json \
  --command 'python3 tools/behavior-tests/ui/classic_faction_personality_strategy_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-faction-edit-raw' \
  --output /tmp/smac-classic-faction-personality-strategy.json --timeout 520 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_faction_personality_strategy.py
```
