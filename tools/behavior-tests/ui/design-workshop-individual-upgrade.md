# Original individual Upgrade Unit from the map

Both cases replay the [Laser Infantry build used for the Workshop upgrade](design-workshop-upgrade.md)
in the original GOG Alien Crossfire 2.0 executable. The private Gaian
source grants Applied Physics and Industrial Base. One case uses the
natural treasury and the other declares a 100-credit starting bonus.
Each builds one Laser Infantry naturally. In MY2104, unit 7 is selected
at Gaia's Landing on tile `(19,67)` with one move available. Its slot 66
design is also the city's current project, and the waiting queue is empty.

| Starting treasury | Original input and observed result |
| --- | --- |
| 14 credits | MENU → Action → Upgrade Unit opens an Operations Director notice explaining a 40-credit upgrade to Laser Squad and the 14-credit reserve. It shows only OK. Enter closes the notice. The selected Laser Infantry, its remaining move, the project and the treasury retain their values. |
| 114 credits, decline | The same Action command opens a 40-credit quote with “Never mind—too expensive” selected and a confirmation row. Enter declines. Ctrl+U reopens the quote with the same default. |
| 114 credits, confirm | Down selects “Very well, make the upgrade.” Enter charges 40 and changes unit 7 from slot 66 to slot 65, Laser Squad. It keeps its owner, location and home base. Native movement spent changes from 0 to 3 thirds and the active selection clears. The HUD displays red “Already Moved.” Clicking the spent unit's tile-stack card shows the same state. |

Gaia's Landing keeps the Laser Infantry project, zero minerals and an
empty waiting queue in all checkpoints. Both designs and the original
Synthmetal Garrison remain active. The confirmed action changes the
original world projection only through the upgraded unit, and the
treasury read shows only the expected 40-credit charge to the Gaians.

The [recording](observations/smacx-gog-2.0-design-workshop-individual-upgrade.json)
contains 14 checkpoints and 191 viewport measurements across the two
cases. Each case has two independent matching original runs. The
measurements include the original Action command and Ctrl+U glyphs,
both dialog outlines, the complete price and reserve text, the visible
choices and focus, and the unit, treasury and city project paint.
Viewport coordinates use unscaled 1024 × 768 pixels with an upper-left
origin and exclusive right and bottom edges. The native trace includes
all seven factions and treasuries. Raw screenshots stay private.

The case covers one infantry unit at home with a prototyped target.
Later turns, upgrade requests away from home, alternative targets and
other starting balances remain untested.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-individual-upgrade.json \
  --command 'python3 -m ui.workshop_individual_upgrade_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-individual-upgrade-raw' \
  --output /tmp/smac-individual-upgrade-observations.json --timeout 540 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_individual_upgrade.py'
```
