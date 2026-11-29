# Original Alien Crossfire report tabs and contextual Datalinks at 800×600

Two independent original Alien Crossfire sessions match at 19
checkpoints on physical 800×600 displays. The pinned game uses the
stock seeded Gaian MY2101 opening. The recorder follows the original
Menu → HQ → Laboratories Status path, switches both Laboratory tabs
and all three Base Operations views, then opens Datalinks from
Laboratory and follows a real article link, Back and Exit.
[Declared case](cases/crossfire-report-navigation.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-report-navigation.json) ·
[Original compact Headquarters icons](crossfire-report-icons.md)

## Laboratory and Base Operations

Direct Headquarters entry opens Laboratory Summary with Technology
selected and Biogenetics in the diagram. The earlier compact Energy
Banks → Laboratory icon route showed Centauri Ecology. In this case
the Technology list shows the owned Centauri Ecology technology.
Clicking Bases replaces the list with Gaia's Landing and its displayed
`+1 (1)/year` output while Biogenetics remains in the diagram.
Clicking Technology restores the original list. After visiting
Base Operations, the Laboratory icon retains the Biogenetics card.

Base Operations opens on Production and Governor. Gaia's Landing
shows Formers, 9/16 minerals and seven turns. Citizens replaces
the project row content with the citizen portrait, and Garrison
shows the Scout Patrol. Clicking Best Bases preserves the selected
Garrison view and shows Gaia's Landing in all eight rankings.
Governor and Production restore their previous displays. The
Governor buttons return with the same labels, and native unit
orders stay fixed.

## Contextual Datalinks

With Laboratory Bases selected, the painted Datalinks button
opens Tech Advances on Biogenetics. The recorder reads the original native
category, article, list top and history at each checkpoint.

| Original action | Article | Native list top | Native history |
| --- | --- | --- | --- |
| Laboratory Datalinks | Biogenetics | 0 | `[140000]` |
| Gene Splicing diagram link | Gene Splicing | 14 | `[140000,140049]` |
| Back | Biogenetics | 11 | `[140000]` |

Back brings Biogenetics to the top visible library row. The
painted Exit closes Datalinks and returns to Laboratory with
Biogenetics still displayed and Technology selected. The prior
Bases selection has reset. Laboratory Close returns to the same
MY2101 map.

## Measured locations

| Original element | Bounds |
| --- | --- |
| Laboratory Technology | `[13,408,123,428]` |
| Laboratory Bases | `[125,408,236,428]` |
| Gaia's Landing lab output | `[177,441,234,451]` |
| Citizens portrait | `[687,72,717,110]` |
| Garrison Scout Patrol | `[682,73,704,97]` |
| Gene Splicing diagram link | `[612,197,762,237]` |
| Datalinks Back and Exit | `[152,334,398,354]` and `[402,334,648,354]` |
| Biogenetics library highlight after Back | `[33,32,207,46]` |

The case records 905 viewport rectangles using half-open
coordinates from the upper left. Measurements include visible tabs,
report panes and content, library rows and scrolling controls,
all 16 category buttons, both sampled diagrams and footer controls.
The recorder compares all seven factions and treasuries, seven
bases and seven units against the opening after each input.
It stores the unchanged native world once. The record covers the
stock navigation and the two articles. Additional report selection,
Governor orders, other help entries, audio and transition timing
remain outside the measured route. Raw screenshots and original
game files stay private.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
with pinned Wine 11.20, `SMAC_UI_WINDOWS_PYTHON_ROOT`, and the private
audio dependencies from the [compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-report-navigation.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_report_navigation_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-report-navigation-800' \
  --output /tmp/smac-report-navigation-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_report_navigation.py'
```
