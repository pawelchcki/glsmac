# Classic Scenario Editor Scout Home and Forces Supported

Two fresh pinned classic `terran.exe` runs under Wine 11.20 match the
Gaian landing and 28 checkpoints. The first two city checkpoints match
the independent first-city tour and Resource view. The route stays
at MY2101. [First city and production](classic-city-production-locations.md),
[declared case](cases/classic-scenario-edit-home.json),
[original observations](observations/smac-gog-classic-scenario-edit-home.json).

The stock Scout is Independent and is stationed at Gaia's Landing.
Selecting the city's **Support** tab shows an empty **Forces Supported**
roster. The lower stationed-unit pane still shows the Scout.

The Scenario Editor's **Edit Unit → Home** opens **Select Home Base** with
None highlighted and Gaia's Landing as the second choice. Selecting
Gaia's Landing and confirming OK updates the original Scout's Home
readout. The selected Scout and base stay in the same tile stack.
Reopening Home still highlights Gaia's Landing.

Opening the city again retains the Support tab and now paints one
icon in **Forces Supported**. Clicking it opens the original menu with
Activate Unit, Edit Unit, Sleep / Board Transport, Hold, and Disband.
The city detail pane names the selected unit **Scout Patrol**, with
Gaia's Landing, one move, and No Orders. Escape dismisses the menu and
restores the same roster view. The stationed-unit readout and exposed
mineral strip stay unchanged.

Selecting None and confirming OK restores **Independent**. The same
Scout stays stationed at Gaia's Landing, and the separate **Forces
Supported** roster is empty again. Reopening Home rereads None and
Cancel closes the chooser.

| Original element | Measured viewport bounds |
| --- | --- |
| Home chooser title frame / list | [205, 259, 819, 283] / [208, 290, 814, 331] |
| None / Gaia's Landing choices | [211, 293, 811, 309] / [211, 312, 811, 328] |
| Home OK / Cancel | [211, 343, 508, 363] / [514, 343, 811, 363] |
| Support tab / Forces Supported frame | [448, 299, 576, 319] / [783, 571, 1016, 759] |
| Assigned unit icon / its opened menu | [890, 658, 905, 685] / [716, 550, 899, 672] |
| City Scout name / Gaia's Landing Home readout | [25, 643, 115, 652] / [17, 687, 98, 698] |

Bounds use half-open 1024×768 pixels with a top-left origin. The original
map treasury, exposed tile coordinates, base label, and marker are
compared within each run. The recorder also checks the exposed treasury
and mineral strip whenever the city is open. Absolute on-map positions,
capture frames, and numeric terrain-dependent city details stay private.
No support expense across turns, additional unit assignments, native
fields, or save persistence is measured here.
[Recorder](classic_scenario_edit_home_original.py),
[evidence tests](../test_classic_scenario_edit_home.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-edit-home.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_edit_home_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-edit-home-raw' \
  --output /tmp/smac-gog-classic-scenario-edit-home.json --timeout 500 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_edit_home.py
```
