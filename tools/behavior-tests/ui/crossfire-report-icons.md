# Original Alien Crossfire Headquarters report icons at 800×600

Two fresh pinned original Alien Crossfire sessions match at 12
checkpoints on physical 800×600 displays. The seeded stock Gaian
opening uses the existing compact fixture. The route opens the
original Menu → HQ → Energy Banks cascade, clicks each icon in
the report strip, and clicks Close on the Score report.
[Declared case](cases/crossfire-report-icons.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-report-icons.json) ·
[Compact city fixture](crossfire-city-viewport.md)

| Icon | Original destination | Selected icon bounds | Sampled report content |
| --- | --- | --- | --- |
| 0 | Laboratory Summary | `[261,546,289,580]` | Centauri Ecology card, three technology links, Technology and Bases tabs, four research progress lines |
| 1 | Gaia's Stepdaughters Budget | `[300,546,328,580]` | Summary, 11 energy reserves, Gaia's Landing Budget, Base Expenditures and Energy Allocation |
| 2 | Gaian Base Operations | `[339,546,367,580]` | Gaia's Landing, Formers at 9/16 minerals with seven turns, Production/Citizens/Garrison tabs, Governor controls |
| 3 | Gaian Secret Project Reports | `[378,546,406,580]` | Empty stock project list, Project Description and Base Locator panes |
| 4 | Gaian Satellite Survey | `[417,546,445,580]` | Satellite Summary selected, Orbital Attack View tab visible, orbital spaceflight status and help panes |
| 5 | Gaian Security Nexus | `[456,546,484,580]` | Formers, Scout Patrol, Unit Types and Automate Units controls |
| 6 | Gaian Alpha Centauri Score | `[495,546,523,580]` | Population +1, Technology +1, total 2 |

The icon centers match the Classic 800×600 observation, with a
39-pixel pitch. Every opening verifies its painted heading and
single selected icon. The two routes to Energy Banks match in full
within the measured report. Each report shows Datalinks at
`[153,342,399,362]` and Close at `[401,342,647,362]`. Click targets
come from the preceding original paint. The bounds are half-open
viewport pixels measured from the upper-left corner. The location
index contains 388 viewport rectangles. Separate native actor points
preserve the original map coordinates.

The final Close returns to the unchanged MY2101 map. At each
checkpoint the recorder compares all seven native factions and
treasuries, including research ownership/targets/progress, and all
seven bases and units against the opening. The saved observation
stores the unchanged native world once. The report tabs and sampled
controls are measured in their visible default state. Clicking
the report-internal tabs, Datalinks, automation controls, sorting
or project and orbital actions remains outside this route. Original
game files and raw pictures stay in private directories.
[Classic report icon route](classic-report-icons.md)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
with pinned Wine 11.20, `SMAC_UI_WINDOWS_PYTHON_ROOT`, and the private
audio dependencies from the [compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-report-icons.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_report_icons_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-report-icons-800' \
  --output /tmp/smac-report-icons-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_report_icons.py'
```
