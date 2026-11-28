# Original Workshop upgrade trace

This case follows the [first-production controls](design-workshop-first-production.md)
with a separate starting source profile. In addition to the existing Applied
Physics replacement, the copied Gaian faction source grants Industrial Base
and a 100-energy bonus. The original initializes native technology IDs 1 and
3 and 111 energy credits. It also supplies already-prototyped Synthmetal
Garrison and Laser Squad designs. Apply also returns the manually authored
Laser Infantry with its prototyped flag set in this fixture. This case uses
natural mineral income and performs each action through original-game controls.

| Checkpoint | Observation |
| --- | --- |
| Workshop Apply and base production | Selecting Laser on the unshielded draft creates a 2-1-1 Laser Infantry in slot 66. The base Change picker highlights it and OK assigns the project. Three ordinary turns produce unit 7 at its home base, Gaia's Landing. |
| Workshop Upgrade | Selecting the built design opens the Operations Director's quote for the 2-2-1 Laser Squad in slot 65. The price is 40 energy credits and the game shows 114 available. |
| Default Enter | The quote closes and the unit, active project, designs, and energy stay unchanged. Reopening the quote restores the default highlight. |
| Down and Enter | The game charges 40 energy, leaving 74. Existing unit 7 keeps its owner, home base, location, and observed movement state and now uses slot 65. The active project also switches to slot 65. Slot 66 leaves the active design table, and the Workshop selects slot 65. |
| Done | The player returns to the map with the upgraded Laser Squad selected. |

The [input](cases/design-workshop-upgrade.json) and
[evidence](observations/smacx-gog-2.0-design-workshop-upgrade.json) bind 23
checkpoints in each of two independently matching original runs.
The quote price, available credits, and selection are read from the rendered
dialog. The available energy is independently checked against native state.
Every checkpoint observes all seven factions, their bases and units, and
their energy reserves. This scenario covers one built source unit with a
single already-prototyped target. Other tech pairs, upgrades with multiple
units or competing targets, insufficient credits, the map shortcut, and
unprototyped targets remain outside its scope.

## Re-record

Use the same Wine, Windows Python helper and original assets as the
[stock case](design-workshop-trace.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-upgrade.json \
  --command 'python3 tools/behavior-tests/ui/workshop_upgrade_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-upgrade-raw' \
  --output /tmp/smac-workshop-upgrade-observations.json --timeout 360
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_upgrade_trace.py'
```
