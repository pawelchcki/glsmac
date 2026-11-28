# Classic Scenario Editor technology and Workshop readback

Two fresh, pinned classic `terran.exe` runs under Wine 11.20 reproduce
the Gaian landing and 45 additional checkpoints. The game starts with
the original faction files. The normal Scenario Editor activation
enables **Edit Technology…** and its `Ctrl+F2` shortcut.
[Gaian landing](classic-landing-locations.md),
[declared case](cases/classic-scenario-technology.json),
[original observations](observations/smac-gog-classic-scenario-technology.json).

**Edit Technologies** opens directly on the Gaians. **Player** opens
a seven-row chooser. Highlighting Hive and choosing Cancel leaves the
Gaian inventory intact. Choosing OK with Hive highlighted displays
the Hive inventory, where the visible Centauri Ecology row reads
Available. The same row reads Discovered for the Gaians. Returning
through Player and OK restores the original Gaian view.

The list shows 12 rows at a time. Clicking the track below the thumb
moves the first visible row from Adv. Ecological Engineering to
Centauri Empathy. The up arrow moves back one row to Centauri Ecology.
Clicking the track above the thumb restores the first page and its
highlighted row. The evidence records every visible caption and status
across these views, representing 23 distinct technology labels.

The Applied Physics row starts at Available. **Toggle** opens the
original breakthrough report, which lists Laser (2) and three
technologies. Its OK returns to Applied Physics marked Discovered.
**Done** closes the inventory, and re-entering Edit Technology keeps
the discovery. After examining the Workshop and returning to the
inventory, Toggle on Applied Physics changes the status back to
Available. Another Done and reopen preserves the restored status.

| Workshop observation | Before grant | After grant | After removal |
| --- | --- | --- | --- |
| Unapplied draft | Scout Infantry | Laser Squad | Scout Infantry |
| Draft cost and combat | 10, 1-1-1 | 20, 2-1-1 | 10, 1-1-1 |
| Labeled weapon and equipment cells | Hand Weapons, Colony Module, Terraforming Unit | Hand Weapons, Laser (2), Colony Module, Terraforming Unit | Hand Weapons, Colony Module, Terraforming Unit |
| Picker highlight | Hand Weapons | Laser | Hand Weapons |

| Original element | Measured viewport bounds |
| --- | --- |
| Edit Technology command | [140, 121, 427, 141] |
| Faction chooser | [200, 265, 823, 504] |
| Inventory frame / list | [114, 230, 910, 540] / [123, 267, 899, 498] |
| Inventory Player / Toggle / Done | [128, 510, 380, 530] / [386, 510, 638, 530] / [644, 510, 896, 530] |
| Applied Physics row | [126, 365, 876, 381] |
| Scrollbar track / first thumb | [876, 290, 895, 476] / [877, 292, 895, 310] |
| Breakthrough frame / OK | [244, 91, 780, 679] / [252, 649, 772, 669] |
| Laser picker cell / Laser glyph | [351, 172, 456, 263] / [387, 176, 419, 183] |

The inventory's actual actions are Player, Toggle, and Done. The
faction chooser supplies Cancel and OK, and the breakthrough report
supplies its own OK. The recorder measures the Workshop draft name,
weapon, price and combat display and all twenty Weapon picker cells.
Coordinates are unscaled 1024×768 viewport pixels from the top left
with exclusive right and bottom edges. Exposed treasury and tile
readouts are compared with each run's original map while still at
MY2101. The recorded Workshop follows the normal interface without
applying a design. Other technology pages and factions, cascading
prerequisites, save persistence, and production remain outside this
route. [Recorder](classic_scenario_technology_original.py),
[evidence tests](../test_classic_scenario_technology.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-technology.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_technology_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-tech-raw' \
  --output /tmp/smac-classic-scenario-technology.json --timeout 560 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_technology.py
```
