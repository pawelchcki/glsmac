# Original Classic Headquarters report icons at 800×600

The pinned Classic original creates a fresh Conquer save at 1024×768 and
opens it in a separate Classic session on a physical 800×600 display.
The route opens Energy Banks from the original Headquarters cascade, then
clicks all seven report icons. Two independent runs agree at twelve
checkpoints. The recorded state includes all seven players, six bases and
nine units from the original save at each checkpoint.
[Declared case](cases/classic-report-icons.json) ·
[Original observations](observations/smac-gog-classic-report-icons.json)

| Icon position | Original destination | Painted content sampled |
| --- | --- | --- |
| 0 | Laboratory Summary | Six technology rows and the Biogenetics card |
| 1 | Spartan Federation Budget | 91 energy reserves and Energy Allocation |
| 2 | Spartan Base Operations | Sparta Command, Ironholm and Bunker 118 |
| 3 | Spartan Secret Project Reports | Project Description and Base Locator |
| 4 | Spartan Satellite Survey | Orbital Spaceflight Not Yet Achieved |
| 5 | Spartan Security Nexus | Formers, Scout Patrol, Unity Rover and Planting/Terraforming |
| 6 | Spartan Alpha Centauri Score | 1 Objectives Achieved |

The measured icon rectangles, highlight state, report headings, sampled
content, panes and Close control use the original viewport's top-left
origin and exclusive right and bottom edges. Icon activation follows
a 39-pixel horizontal pitch. The original Budget reached through the
menu and through its icon has the same observed contents and selection.
Close on Score returns to the map in MY2169. Report internals such as
sorting, satellite actions and alternate content remain open.
[Original compact Headquarters cascade](classic-reports-viewport.md)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
including `SMAC_UI_WINDOWS_PYTHON_ROOT`.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-report-icons.json \
  --command 'python3 -m ui.classic_report_icons_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-report-icons' \
  --output /tmp/smac-classic-report-icons.json --timeout 600 --repeat 2 --jobs 1
python3 -m unittest discover -s tools/behavior-tests -p 'test_classic_report_icons.py'
```
