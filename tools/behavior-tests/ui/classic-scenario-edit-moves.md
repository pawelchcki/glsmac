# Classic Scenario Editor Moves Expended

Two fresh pinned classic `terran.exe` runs under Wine 11.20 match
the Gaian landing and 16 new checkpoints. The first seven checkpoints
also match the earlier Edit Unit route through the Moves draft.
[Edit Unit and Scout morale](classic-scenario-edit-unit.md),
[declared case](cases/classic-scenario-edit-moves.json),
[original observations](observations/smac-gog-classic-scenario-edit-moves.json).

The stock Scout starts with one move. Vehicle Data shows zero for
Damage Incurred, Moves Expended, and Year to End Lurking. Entering 2
in **Moves Expended (times three)** appends to the visible zero and
paints `02`. In this case, the original **OK** accepts the edit and
returns to the map with **Moves: 0 1/3** and **No Orders**. Reopening
Data displays `2`, while Damage Incurred and Year to End Lurking
still display `0`.

Replacing the `2` with `0` and confirming with OK restores
**Moves: 1**. Data opens again with all three fields at zero. The
Scout's identity, home, morale, portrait, flag, and combat values
stay the same. The selected Scout and Gaia's Landing remain in the
same stack, and the normal map is visible at the end.

| Original element | Measured viewport bounds |
| --- | --- |
| Vehicle Data title frame / fields frame | [205, 259, 819, 283] / [208, 290, 814, 368] |
| Moves Expended caption / value selection | [215, 321, 431, 336] / [431, 317, 439, 337] |
| Draft `02` / committed `2` glyphs | [430, 321, 446, 333] / [431, 321, 438, 333] |
| Vehicle Data OK / Cancel | [211, 380, 508, 400] / [514, 380, 811, 400] |
| Fractional / restored move display | [15, 698, 81, 707] / [15, 698, 61, 707] |
| Scout tile stack card | [208, 706, 275, 756] |

The trace measures all three field labels, value glyphs, and selections,
both footer controls, and the Scout and base stack cards. Coordinates are
half-open 1024×768 viewport pixels with a top-left origin. Treasury,
the exposed selected tile coordinates, and the exposed base caption and
marker are checked within each run. Actual world positions and raw
screenshots stay private. The case remains at MY2101. Executing movement,
turn advancement, other values, and save persistence remain outside it.
[Recorder](classic_scenario_edit_moves_original.py),
[evidence tests](../test_classic_scenario_edit_moves.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-edit-moves.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_edit_moves_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-edit-moves-raw' \
  --output /tmp/smac-gog-classic-scenario-edit-moves.json --timeout 440 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_edit_moves.py
```
