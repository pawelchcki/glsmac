# Classic production queue templates across two cities

Two fresh original classic `terran.exe` runs under Wine 11.20 match
all 43 checkpoints. The case repeats the original two-city founding
through Test Grove’s first city window in MY2101. Gaia’s Landing opens with Formers and an
empty queue. Inserting Scout Patrol and Colony Pod into the waiting
list leaves Formers as the current project and switches that city’s
Governor off.
[Two-city founding](classic-governor-base-scope.md),
[declared input](cases/classic-queue-template.json),
[original observations](observations/smac-gog-classic-queue-template.json).

Right-clicking the first queue row opens the original context menu.
**Save current list to template** opens eight slots. Slot 1 starts
as **Template 1**. The native name field accepts **Twin Queue**.
Confirming the name opens an overwrite prompt with **No** selected.
Selecting **Yes** and clicking **OK** stores the template and
preserves the source city’s visible waiting list.

Test Grove begins with Scout Patrol and an empty queue. Adding Formers
as its only waiting item switches off its Governor too. **Load template
into list** shows **Twin Queue** in slot 1. Escape leaves that waiting
Formers in place. Reopening the menu and choosing Twin Queue immediately
replaces the waiting list with Scout Patrol and Colony Pod.

The open Test Grove city still paints Scout Patrol as the current
project just after loading. Closing the city and opening **Gaian Base
Operations** before another queue edit shows Formers as the current
project in both cities. Reopening Test Grove confirms current Formers
and both waiting items. Deleting the first waiting item moves Colony
Pod to row 1. The previous and next city arrows confirm Gaia’s Landing
still has both orders and Test Grove still has only Colony Pod.

| Original element | Measured viewport bounds |
| --- | --- |
| Queue button / first row selection | [143, 574, 238, 594] / [148, 598, 233, 612] |
| Picker Insert / OK | [512, 505, 612, 525] / [306, 505, 406, 525] |
| Save / Load in the occupied-row context menu | [185, 666, 405, 686] / [185, 686, 405, 706] |
| Name field / selected default text | [178, 366, 844, 398] / [300, 371, 375, 390] |
| Typed name glyphs | [300, 375, 379, 386] |
| Overwrite No / Yes / OK | [182, 377, 839, 397] / [182, 399, 839, 419] / [182, 429, 839, 449] |
| Previous / next city arrow | [270, 585, 288, 618] / [737, 585, 755, 618] |

The trace measures the eight queue rows and their focus, picker cards
and actions, context menus, template slots and modal contents. Test
Grove’s picker includes a separate **(Relocate) Headquarters** card.
Rectangles use half-open 1024×768 viewport coordinates from the top
left. The recorder checks Gaian treasury when visible and preserves
per-run forecasts, stocks and raw frames privately.

The observed transfer is between two cities in the same original
session. The trace covers MY2101 with the active projects and visible
queues read separately. Turn progression, unit completion, template
storage across sessions and other factions remain open.
[Original recorder](classic_queue_template_original.py),
[evidence tests](../test_classic_queue_template.py).

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-queue-template.json \
  --command 'python3 tools/behavior-tests/ui/classic_queue_template_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-queue-template-raw' \
  --output /tmp/smac-gog-classic-queue-template.json --timeout 550 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_queue_template.py
```
