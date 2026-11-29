# Classic Advanced Governor Settings

Two fresh original classic `terran.exe` runs under Wine 11.20 match
27 checkpoints from the stock Gaian MY2101 opening. The first city Tour
and default Governor city match prior original evidence.
[City Governor controls](classic-city-governor.md),
[declared input](cases/classic-advanced-governor.json),
[original observations](observations/smac-gog-classic-advanced-governor.json).

Opening **Gaian Base Operations**, selecting Gaia's Landing, and
clicking **Advanced Settings** exposes 19 checkboxes. **Governor is
active** is checked, and the option allowing multiple priorities is
clear. Checking the option and clicking **Cancel** leaves Formers in
production. Reopening the settings shows the box clear.

Checking the option again and clicking **OK** switches the visible
production report from Formers to Colony Pod at MY2101, before any city
priority input. The settings reread shows the option checked. In the
city, **Explore** and then **Discover** give two simultaneous highlights,
and both survive closing and reopening the city. Clicking Explore
again removes its highlight and keeps Discover active. Clicking Discover
again clears the last highlight and switches the Governor off. Colony
Pod stays in production. The independent report reads **Governor Off**,
and the settings still show multiple priorities checked.

The two openings show 12 and 13 minerals for Formers.
Each keeps its own stock when canceled and shows 11 minerals for Colony
Pod after confirmation and after switching automation off.

| Original element | Measured viewport bounds |
| --- | --- |
| Advanced Settings button | [13, 712, 236, 732] |
| Settings title / options frames | [176, 139, 847, 163] / [179, 170, 842, 594] |
| Governor active / multiple-priority checkboxes | [185, 174, 203, 192] / [185, 196, 203, 214] |
| Multiple-priority row / its glyphs | [206, 196, 839, 215] / [210, 200, 779, 215] |
| Settings OK / Cancel | [183, 606, 508, 626] / [514, 606, 839, 626] |
| Explore / Discover / Governor | [180, 73, 290, 91] / [294, 73, 404, 91] / [430, 73, 594, 91] |
| Report Formers / Colony Pod | [493, 74, 539, 83] / [492, 74, 554, 85] |
| Report Governor Off | [260, 85, 332, 94] |

The trace measures all 19 checkbox rows, both settings buttons, the
Base Operations row and controls, and the city priority strip and
project. Bounds use half-open 1024×768 viewport pixels with top-left
origin. Each run checks treasury at all 27 points and the selected
tile and base anchor on five exposed maps. Exact world coordinates,
landscape-dependent mineral conversion and estimates, and raw frames
stay private. Other Governor options, arrow behavior, other cities,
later turns, and save persistence remain unverified.
[Base Operations trace](classic-base-operations.md),
[recorder](classic_advanced_governor_original.py),
[evidence tests](../test_classic_advanced_governor.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-advanced-governor.json \
  --command 'python3 tools/behavior-tests/ui/classic_advanced_governor_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-advanced-governor-raw' \
  --output /tmp/smac-gog-classic-advanced-governor.json --timeout 510 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_advanced_governor.py
```
