# Classic Scenario Editor Scout Damage Incurred

Two fresh pinned classic `terran.exe` runs under Wine 11.20 match the
Gaian landing and 29 checkpoints, including six shared Edit Unit
checkpoints through the original zeroed Vehicle Data form.
[Edit Unit and Scout morale](classic-scenario-edit-unit.md),
[declared case](cases/classic-scenario-edit-damage.json),
[original observations](observations/smac-gog-classic-scenario-edit-damage.json).

The stock Scout starts undamaged. **Edit Unit → Data** shows Damage
Incurred (times ten), Moves Expended (times three), and Year to End
Lurking at zero. Entering `05` and confirming OK adds **Damaged:
50%** to the Scout HUD. The remaining No Orders line moves down and
both Scout status bars turn yellow. Reopening Data reads `5`. The
other fields still read zero. Confirming `0` restores the original
HUD and green status bars.

The same original form accepts `10`, and the Scout HUD shows red
**Damaged: 100%**. Both colored status bars are absent. The next
edit accepts `11`, which the form rereads, while the HUD still
shows **100%** in red. The Scout stays selected with one move and
No Orders, and remains in the Gaia's Landing tile stack. Returning
the value to zero restores the undamaged paint and rereads zero.

| Original element | Measured viewport bounds |
| --- | --- |
| Data title frame / fields frame | [205, 259, 819, 283] / [208, 290, 814, 368] |
| Damage Incurred caption / zero selection | [215, 298, 412, 313] / [431, 294, 439, 314] |
| Data OK / Cancel | [211, 380, 508, 400] / [514, 380, 811, 400] |
| Damage label / 50% / 100% | [15, 712, 71, 723] / [75, 712, 99, 721] / [75, 712, 106, 721] |
| Undamaged unit and stack bars | [20, 583, 22, 604] / [217, 714, 219, 735] |
| 50% unit and stack bars | [20, 583, 22, 593] / [217, 714, 219, 724] |
| No Orders undamaged / damaged | [15, 712, 70, 721] / [15, 726, 70, 735] |

The recorder measures all three Data labels, fields, selections and
footer buttons, the Scout HUD, and the unchanged tile stack. Coordinates
use half-open 1024×768 viewport pixels with a top-left origin. Each
run checks original treasury, the selected tile where exposed, and
the base caption and marker on the map. Actual map coordinates and raw
screenshots stay private. The original turn stays at MY2101. The
100% result describes the observed HUD display at stored values 10
and 11. The maximum accepted input, combat and healing, movement,
later turn behavior, and save persistence remain outside the case.
[Recorder](classic_scenario_edit_damage_original.py),
[evidence tests](../test_classic_scenario_edit_damage.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-edit-damage.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_edit_damage_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-edit-damage-raw' \
  --output /tmp/smac-gog-classic-scenario-edit-damage.json --timeout 510 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_edit_damage.py
```
