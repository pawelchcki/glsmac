# Classic Headquarters Energy Banks and Laboratory reports

Two fresh original classic `terran.exe` runs under Wine 11.20 match the
frozen [Gaian landing](classic-landing-locations.md) and nine new report
checkpoints. The route stays in MY2101.
[Case](cases/classic-hq-reports.json),
[original evidence](observations/smac-gog-classic-hq-reports.json).

The original Menu and HQ cascade open Energy Banks. Its second footer icon
stays selected, and selecting the first icon opens Laboratory. Technology
lists Centauri Ecology. Bases replaces that row with Gaia's Landing.
Selecting Technology again restores the initial list.

The original Centauri Empathy link opens its technology card, which has
two links on the left and one on the right. Clicking its Centauri Ecology
link restores the original graph. The Energy Banks footer icon then restores
the budget. Close returns to the map with the same energy reserves and
MY2101 still visible.

| Original report element | Measured viewport bounds |
| --- | --- |
| Map energy label glyphs | [789, 743, 828, 754] |
| Laboratory icon in Energy Banks | [262, 714, 290, 748] |
| Energy Banks icon in Laboratory | [304, 714, 332, 748] |
| Ecology's Centauri Empathy link | [639, 241, 829, 281] |
| Empathy's Centauri Ecology link | [195, 297, 385, 337] |
| Datalinks and Close | [265, 510, 511, 530] and [513, 510, 759, 530] |

The trace measures the HQ cascade, budget panes, labels and values,
Gaian emblem, all seven report icons, Laboratory tabs, list labels,
card, links, connectors, progress bands and footer controls. Coordinates
use unscaled 1024×768 viewport pixels with a top-left origin and exclusive
right and bottom edges.

The observed budget preserves zero loan and maintenance and zero
Headquarters cost. Laboratory shows 13 tech cost and zero accumulated.
The generated classic opening can vary its initial reserves and research
forecast. Each run checks that the original budget and map HUD agree on
reserves, and compares the exact budget value paint after reopening.
It also checks that Laboratory's per-turn value, forecast text and marker
pixels stay fixed as the tabs and links change. Those run-specific readings
remain private. Both accepted runs showed 11 reserves with one tech
point per turn. The trace reads classic screen paint throughout. Hidden
native and opponent fields, advancing
turns, other report icons and alternate technology graphs remain open.
[Recorder](classic_hq_reports_original.py), [evidence tests](../test_classic_hq_reports.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
load the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-hq-reports.json \
  --command 'python3 tools/behavior-tests/ui/classic_hq_reports_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-hq-raw' \
  --output /tmp/smac-classic-hq-reports.json --timeout 340 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_hq_reports.py
```
