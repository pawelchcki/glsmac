# Classic Scenario Editor Edit Unit and Scout morale

Two fresh pinned classic `terran.exe` runs under Wine 11.20 match the
Gaian landing and 38 new checkpoints. Activating the Scenario Editor
enables **Edit Unit…** and its `Ctrl+Shift+F1` shortcut. The route
starts from the stock game with its original selected Scout.
[Gaian landing](classic-landing-locations.md),
[declared case](cases/classic-scenario-edit-unit.json),
[original observations](observations/smac-gog-classic-scenario-edit-unit.json).

The original editor opens directly on the selected tile. Its caption
reads **Editing Unit (Gaia's Landing)** at first and **Editing Unit (0)**
after the first Vehicle Data visit. The selected unit pane and tile stack
identify the Scout throughout. The main editor shows seven flags and
the Morale, Data, Player, Home, OK, and Cancel buttons. Checking **Unit
counts as objective** marks that row in the draft. The main Cancel
returns to the map, and reopening shows all seven flags clear again.

**Data** shows Damage Incurred (times ten), Moves Expended (times three),
and Year to End Lurking, each at zero. Clicking the Moves field and typing
2 paints `02`. Cancel returns to the map with one remaining move.
The next Vehicle Data visit rereads all three zeroes. Its OK preserves
the same Scout status. **Player** lists Aliens and the seven playable
factions, with Gaians highlighted. Drafting Hive and canceling keeps
the existing Scout. **Home** offers None and Gaia's Landing. Drafting
Gaia's Landing and canceling leaves the Scout Independent.

**Morale** shows all seven choices and starts on Very Green. Cancel
discards a Hardened draft and reopening starts again on Very Green.
The next Hardened selection confirmed by OK immediately paints Hardened
in the Scout HUD and remains selected on another visit. Selecting Very
Green and pressing OK restores the original Very Green (+) HUD. The
chooser rereads Very Green, and the same city and Scout remain in the
tile stack throughout the map observations. The painted Scout flag
extends three pixels up and left in both the unit pane and stack card
while Hardened is active, and both flags return to their original
bounds after restoration.

| Original element | Measured viewport bounds |
| --- | --- |
| Scenario menu Edit Unit command | [140, 81, 427, 101] |
| Edit Unit title frame / flags list | [146, 259, 877, 283] / [149, 290, 872, 450] |
| Objective checkbox | [155, 294, 173, 312] |
| Edit Unit OK / Cancel | [635, 462, 749, 482] / [755, 462, 869, 482] |
| Vehicle Data fields / Moves draft glyphs | [208, 290, 814, 368] / [430, 321, 446, 333] |
| Owner list / Home list | [208, 290, 814, 445] / [208, 290, 814, 331] |
| Morale list / Hardened row | [179, 290, 842, 450] / [182, 360, 839, 377] |
| Morale OK / Cancel | [183, 462, 508, 482] / [514, 462, 839, 482] |
| Scout HUD Hardened glyphs | [15, 670, 68, 679] |
| Hardened Scout flag in unit pane / stack | [16, 579, 35, 605] / [213, 710, 232, 736] |

Bounds are half-open 1024×768 pixels with a top-left origin. Each run
compares original treasury throughout, original tile coordinates
where exposed, and Gaia's Landing label and base marker on the map.
Random map positions and raw captures stay private. The case records
same-session morale and cancellation. It ends at MY2101. Damage,
committed movement edits, changed ownership or home, turn effects, and
save persistence remain outside this route.
[Recorder](classic_scenario_edit_unit_original.py),
[evidence tests](../test_classic_scenario_edit_unit.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-edit-unit.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_edit_unit_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-edit-unit-raw' \
  --output /tmp/smac-gog-classic-scenario-edit-unit.json --timeout 530 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_edit_unit.py
```
