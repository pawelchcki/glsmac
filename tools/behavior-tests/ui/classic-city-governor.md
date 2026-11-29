# Classic city Governor objectives

Two fresh original classic `terran.exe` runs under Wine 11.20 match
16 checkpoints from the stock Gaian MY2101 city. The landing and
first-use city Tour match the prior original city evidence.
[Original city Tour](classic-city-production-locations.md),
[declared input](cases/classic-city-governor.json),
[original observations](observations/smac-gog-classic-city-governor.json).

Gaia's Landing starts with Governor enabled, no specific objective
highlighted, and Formers in production. Clicking **Governor** turns
automation off and keeps Formers. Reopening the city preserves both.
The four objective buttons on the top strip then produce these visible
results.

| Original input | Highlight | Current production |
| --- | --- | --- |
| Explore | Explore | Colony Pod |
| Discover | Discover | Colony Pod |
| Build | Build | Formers |
| Conquer | Conquer | Scout Patrol |

These changes appear directly in the production pane without a
confirmation dialog. **Conquer** stays active after reopening the city
and after clicking Conquer again. Clicking the central **Governor**
control then turns automation off and keeps Scout Patrol. Gaian Base
Operations independently reads **Governor Off** and **Scout Patrol**.
The mineral stock meets its cost of 10, and the report shows
**Turns: 0**. No production completion occurs in this MY2101 route.

| Original element | Measured viewport bounds |
| --- | --- |
| Explore / Discover | [180, 73, 290, 91] / [294, 73, 404, 91] |
| Left arrow / Governor / right arrow | [407, 72, 427, 92] / [430, 73, 594, 91] / [597, 72, 617, 92] |
| Build / Conquer | [620, 73, 730, 91] / [734, 73, 844, 91] |
| Formers / Colony Pod / Scout Patrol project captions | [43, 643, 98, 652] / [32, 643, 108, 652] / [25, 643, 115, 652] |
| Scout production grid / zero-turn estimate | [18, 659, 126, 720] / [43, 729, 101, 738] |
| Base Operations Governor Off / project stock | [260, 85, 332, 94] / [730, 74, 767, 85] |

The trace measures the seven top-strip controls, current city project,
project pane and queue, the map base badge, and the Base
Operations row and controls. City and report bounds use half-open
1024×768 viewport pixels with a top-left origin. The map badge is
measured relative to the actual base caption, whose absolute location
varies with the original opening. The recorder checks
treasury at all 16 checkpoints and the selected tile and base anchor
at four map checkpoints. A pilot and two initial recordings showed the
map production subtitle could retain older text, draw updated text, or
briefly overlay both. The recorder keeps its measured bounds and any
readable text alongside the private frames, map coordinates, and
landscape-dependent production figures. Both exact runs display
`(Conquer: Scout Patrol)` while Conquer is active. Their Formers
grids show 12 filled cells, and the final report reads `(11/10)`.
An earlier opening shows 13 filled Formers cells. The recorder checks
that the first deactivation and reopen preserve each city's own stock.
Advanced Settings, arrow effects, later turns, and decisions on other
cities remain unverified.
[Base Operations trace](classic-base-operations.md),
[recorder](classic_city_governor_original.py),
[evidence tests](../test_classic_city_governor.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-city-governor.json \
  --command 'python3 tools/behavior-tests/ui/classic_city_governor_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-city-governor-raw' \
  --output /tmp/smac-gog-classic-city-governor.json --timeout 510 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_city_governor.py
```
