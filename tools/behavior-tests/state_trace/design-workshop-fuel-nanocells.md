# Original Fuel Nanocells and Needlejet fuel

These paired observations use the pinned GOG Alien Crossfire 2.0 `terranx.exe` and the original 1024×768 viewport. Both open a Citizen Gaian game with seed 1 on the declared 40×80 arid map. The isolated faction text adds Doctrine: Air Power (`DocAir`) and Matter Compression (`MatComp`) to the original Gaian Ecology setup. The recorder hashes the private map and original and changed faction text. It uses the original Scenario Editor controls to create one Green aircraft at Gaia’s Landing (19,67) after putting the starting Scout on hold. The editor is switched off before the measured flight. The observed operation is prototype authoring, placement and flight. City construction and technology research are outside this fixture.

## Design and field comparison

| Observation | Gun Needlejet | Nanocell Gun Needlejet |
| --- | --- | --- |
| Committed native slot, chassis, weapon, armor, reactor | 65, 5, 0, 0, 1 | 66, 5, 0, 0, 1 |
| Ability flags | 0 | 134217728 |
| Workshop quote before leaving | 16 minerals | 24 minerals |
| Painted unit stats | `(1-1-10)` | `(1-1-12, NANOCELL)` |
| Selected at Gaia’s Landing | 10 moves, green `20/20` fuel | 12 moves, green `24/24` fuel |
| One east move to (21,67) | 9 moves, green `19/20` fuel | 11 moves, green `23/24` fuel |
| First confirmed Turn Complete off-base | 10 moves, yellow `10/20` fuel | 12 moves, yellow `12/24` fuel |
| Second confirmed Turn Complete at same tile | Aircraft absent by settled MY2102 | Aircraft absent by settled MY2102 |

The same original Workshop sequence runs before either aircraft is placed. Selecting the stock design and opening Special Ability exposes No Special Ability, Air Superiority and Fuel Nanocells. Focus traverses the actual rows before Return selects Fuel Nanocells. The preview paints a two-line name, `1-1-12 NANOCELL` and the changed quote. Apply adds the new slot, leaving the stock design available. The editor’s real Create Unit picker contains both choices, each independently selected in its branch. Both placements create Gaian runtime unit 7, with Gaia’s Landing as home base 0.

The first move costs 3 in the original observed movement field in both branches. The first confirmed Turn Complete retains the selected aircraft at (21,67) in MY2101 while movement spent resets to 0 and the native work field changes from 0 to 1. Gaia's energy rises from 11 to 12 and the Landing's mineral stock grows from 9 to 10 during that phase. The second confirmation leaves neither aircraft in the settled world by MY2102 and clears the vehicle-present bit on (21,67). The evidence is the sampled unit table and empty aircraft HUD, including the same tile coordinates and the new year. A transient removal message or animation and the internal meaning of the work byte are outside the observations.

## Reproduction and locations

The recorder measures each Workshop control, selected ability row, two-line preview and cost. It also measures the editor warning, Create Unit menus and reachable picker pages, aircraft HUD, tile labels, selected stack card, Turn Complete, and both original Operations Director choices and their focus transitions each time. Bounds are top-left viewport pixels with exclusive right and bottom edges. The fuel bounds are from actual glyph pixels. The Nanocell name wraps and lowers its fuel display by 14 pixels. At every flight checkpoint the original native world includes all seven players, with the two sampled tiles, map camera, turn, editor state, treasury, city mineral fields and active selection.

Use `compare.py record` with `state_trace/cases/design-workshop-fuel-nanocells.json`, the `state_trace/workshop_fuel_nanocells_original.py` adapter, `--repeat 2` and `--jobs 1`. The frozen JSON is in `state_trace/observations/smacx-gog-2.0-design-workshop-fuel-nanocells.json`. Each recorded branch requires an exact match across independent original sessions. Private original renders, game files, and logs remain in the supplied artifacts directory.
