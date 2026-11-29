# Classic Scenario Editor reversible Scout ownership

Two fresh pinned classic `terran.exe` runs under Wine 11.20 match the
Gaian landing and 32 checkpoints. The route starts with the stock
Independent Scout. **Create Unit** adds one Gaian Formers at Gaia's
Landing through the original UI, keeping a playable Gaian unit on the
same tile when the Scout changes owner. A private preliminary run
without Formers advanced to MY2102 after the transfer.
[Create Unit](classic-scenario-create-unit.md),
[declared case](cases/classic-scenario-edit-owner.json),
[original observations](observations/smac-gog-classic-scenario-edit-owner.json).

**Edit Unit → Player** initially highlights Gaians for the Scout. The
chooser offers Aliens and the seven playable factions. Choosing Hive
and confirming OK repaints the Scout's card blue. The base remains
Gaian and the active unit switches to Formers. Clicking the now-foreign
Scout card on the map leaves Formers selected.

Pressing `V` before opening Edit Unit brings up **Select Unit to Edit**
for the same tile. Its rows show Formers and Scout Patrol with green
and blue owner markers respectively. Selecting the second icon and
confirming opens the Scout's editor. Player rereads Hive. Selecting
Gaians and confirming restores the green Scout card. After returning
from View mode, the Scout can be selected normally and its original
Independent, Very Green (+), one-move, and No Orders readouts return.

Gaia's Landing's original **Support** tab shows both stationed units
throughout. The Scout color follows the owner edit in the city's
stationed pane. **Forces Supported** retains only the Formers icon and
the visible mineral strip remains identical within each repetition.
The same two units share the tile at the end at MY2101.

| Original element | Measured viewport bounds |
| --- | --- |
| Owner chooser list / OK | [208, 290, 814, 445] / [211, 457, 508, 477] |
| Scout map card / colored owner marker | [274, 706, 341, 756] / [282, 713, 298, 736] |
| View mode unit picker list | [208, 338, 814, 427] |
| Formers / Scout picker highlight | [211, 344, 261, 382] / [211, 384, 261, 422] |
| Unit picker OK / Cancel | [211, 439, 508, 459] / [514, 439, 811, 459] |
| City's stationed Scout flag | [313, 711, 329, 734] |
| Forces Supported frame / Formers icon | [783, 571, 1016, 759] / [880, 665, 921, 694] |

Coordinates are half-open 1024×768 viewport pixels with a top-left
origin. Treasury and exposed tile/base paint are checked within each
original run. Raw frames and actual map coordinates stay private.
Consequences in a later turn, changes involving other owners or tiles,
and save persistence remain outside this case.
[Recorder](classic_scenario_edit_owner_original.py),
[evidence tests](../test_classic_scenario_edit_owner.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-edit-owner.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_edit_owner_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-edit-owner-raw' \
  --output /tmp/smac-gog-classic-scenario-edit-owner.json --timeout 530 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_edit_owner.py
```
