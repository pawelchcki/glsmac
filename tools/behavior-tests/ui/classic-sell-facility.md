# Classic city Scrap and Recycle

Two fresh runs of pinned classic `terran.exe` under Wine 11.20 match
35 checkpoints. The first 15 match the previous original Recycling Tanks
installation through **Edit Base Facilities**. The recorder then
deactivates the editor, checks the disabled Scenario commands, and
reopens the ordinary city with Recycling Tanks still present.
[Recycling Tanks editor fixture](classic-scenario-base-facilities.md),
[declared input](cases/classic-sell-facility.json),
[original observations](observations/smac-gog-classic-sell-facility.json).

Left-clicking Recycling Tanks opens the facility menu with **Never Mind**
focused. The other choices are **Consult Datalinks**, **Scrap and
Recycle**, and **Scrap and Recycle Recycling Tanks at ALL bases**.
The local **Scrap and Recycle** choice opens an Operations Director
confirmation offering 20 energy. Confirming its default **Never Mind**
preserves the Tanks, resource intake, and starting treasury.

Reopening the sale, selecting **Scrap and Recycle** in the confirmation,
and clicking OK raises the city treasury by 20. The Tanks row disappears,
and the visible Nutrients, Minerals, and Energy intake columns
immediately return to their pre-installation values. Clicking the old
Tanks row location leaves the city unchanged. The ordinary map reads
the same increased balance, and reopening the city preserves the sale.
The city keeps Headquarters, one citizen, Formers and 12 filled mineral
cells.

Opening the remaining Headquarters facility and trying the local scrap
command in the same turn displays the Operations Director's one-facility-
per-turn notice. Dismissing it leaves Headquarters, the three intake
rows, and the energy balance unchanged. All visible year readbacks stay at
MY2101.

| Original element | Measured viewport bounds |
| --- | --- |
| Recycling Tanks city row | [720, 140, 808, 151] |
| Facility menu title / illustration | [177, 243, 851, 270] / [178, 273, 378, 393] |
| Facility menu local Scrap and Recycle / OK | [183, 443, 838, 463] / [183, 501, 838, 521] |
| Confirmation title / body | [177, 264, 851, 291] / [383, 294, 846, 342] |
| Confirmation Never Mind / Scrap and Recycle / OK | [183, 427, 838, 447] / [183, 449, 838, 468] / [183, 479, 838, 499] |
| City / map energy readback | [183, 474, 240, 485] / [789, 743, 845, 754] |
| Same-turn denial message / OK | [389, 325, 816, 340] / [182, 454, 840, 474] |

Bounds use half-open 1024×768 viewport pixels with a top-left origin.
All four facility-menu choices, both confirmation choices, the dialog
illustrations and any displayed text are measured. The recorder checks
the treasury at 22 exposed points and tile and base anchor at six map
points. Treasury and resource changes compare each run's visible values
to its own opening. The exact pair read 11→31. An earlier independent
opening read 12→32. Exact world coordinates, per-run values and raw
frames stay private.
The same-turn follow-up target is Headquarters. A second otherwise
saleable facility, the all-bases
option, Datalinks, later turns, and save persistence remain unverified.
[Recorder](classic_sell_facility_original.py),
[evidence tests](../test_classic_sell_facility.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-sell-facility.json \
  --command 'python3 tools/behavior-tests/ui/classic_sell_facility_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-sell-facility-raw' \
  --output /tmp/smac-gog-classic-sell-facility.json --timeout 525 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_sell_facility.py
```
