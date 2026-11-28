# Original coastal Workshop Foil and armored Transport

The original GOG Alien Crossfire 2.0 game uses the Gaian/Citizen opening
with seed 1. The 40 × 80 synthetic map adds a shallow patch of 31 tiles,
with upper-left tile-coordinate bounds `[20,63,27,72]` and contour 50.
The native tile reader confirms Gaia's Landing sits on land at `(19,67)`
beside shallow tiles `(20,66)`, `(20,68)`, and `(21,67)`. The original
assigns the shallows to region 65. The recorder adds `DocFlex` and
`Indust` to the copied Gaian starting bonuses, retaining Ecology. Native
IDs 1, 6 and 36 confirm Industrial Base, Centauri Ecology and Doctrine:
Flexibility.

| Control | Observed response |
| --- | --- |
| Open Workshop and Chassis | The original draft defaults to a Sea Colony Pod in empty slot 68, with chassis 3 and weapon 17. The picker shows nine cells. Infantry and Foil have names and display Land 1 and Sea 4 respectively. |
| Choose Infantry, hover Foil, Escape | Selecting Infantry changes the draft chassis to 0 and the quote from 56 to 24 minerals. Hovering Foil moves the visible border while the native selection stays on Infantry. Escape returns to the Infantry draft. |
| Reopen and choose Foil | The original restores chassis 3 and the 56-mineral Sea Colony Pod preview. Clicking the unlabelled cell beside Foil closes the picker and keeps the draft on Foil. |
| Pick Troop Transport and Synthmetal Armor | The original adds weapon 19 and armor 1 through the respective pickers. The Transport preview quote is 24 minerals without armor and 32 with Synthmetal. |
| Apply, Done, reopen, and reselect | The active table gains slot 68 Transport with the same Foil, Troop Transport, and armor. Its Fission reactor ID is 1, raw cost is 4, and its native prototyped flag is set. Reselecting it reproduces the 32-mineral quote, `0-2-3` preview and `Cargo: 2`. |

The [recording](observations/smacx-gog-2.0-design-workshop-coastal-foil.json)
contains 20 checkpoints and 260 measured elements from each of two
independently matching runs. The observer checks the native shoreline before
and after the sequence, compares all seven factions' world records, and
compares the other active design rows throughout. The new Transport stays
unbuilt.

Measurements use unscaled 1024 × 768 pixels with an upper-left origin and
exclusive right and bottom edges. The Chassis frame is `[239,168,784,546]`,
and the Foil cell is `[567,172,672,263]`. The trace measures each visible
cell and name on the observed Chassis, Weapon and Armor pages. The bottom
Workshop chrome clips portions of the last Weapon row. Those rectangles
use the surviving stroke pixels. The recorded Chassis and Armor labels
include separate type and numeric glyph bounds. The rendered asset
screenshots remain private.

Later Weapon pages, moving artwork, other coasts and chassis, production,
launch, cargo commands and built-unit use remain outside this case.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-coastal-foil.json \
  --command 'python3 -m ui.workshop_coastal_foil_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-coastal-foil-raw' \
  --output /tmp/smac-coastal-foil-observations.json --timeout 355 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_coastal_foil.py'
```
