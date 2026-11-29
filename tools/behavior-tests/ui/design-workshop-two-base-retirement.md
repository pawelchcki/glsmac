# Original Workshop Retire across two cities

This Alien Crossfire case repeats the
[two-city Workshop Upgrade preparation](design-workshop-two-base-upgrade.md)
through the selected Laser Infantry design. The original builds two Laser
Infantry units in ordinary production, one in Gaia's Landing and one in
Garden of Paradise. The preparation uses the declared arid map and faction
inputs, and the original Scenario Editor places one Colony Pod and sets
Garden's starting mineral stock for the second build. The editor is off
during production and Retire. The capture verifies the full preparation
against the 25 independently recorded original checkpoints before it begins
the new Retire sequence in MY2105.

| Original action | Observation |
| --- | --- |
| Retire, then default Enter | The Chief Engineer warns that two Laser Infantry units will be disbanded. The default “Never mind” response preserves both units and both queues. Reopening the warning again selects that response. |
| Down and Enter | The original removes units 7 and 8 and frees design slot 66. Both active projects switch to Stockpile Energy. Gaia's Landing retains the waiting Scout Patrol. Garden of Paradise retains Scout Patrol followed by Laser Squad. The two cities retain their mineral stocks of one and zero, and energy stays at 115. |
| Done and return to map | Both cities already have the new native project. Garden paints Stockpile Energy beneath its name, while Gaia's Landing still paints Laser Infantry. |
| Inspect both city queues and return | Both city panels paint Stockpile Energy. Both project pickers omit Laser Infantry and still offer Laser Squad. When the player returns to the map after inspecting both, both map captions show Stockpile Energy. |

The [case](cases/design-workshop-two-base-retirement.json) and
[evidence](observations/smacx-gog-2.0-design-workshop-two-base-retirement.json)
contain 12 checkpoints and 481 element rectangles from two matching original
runs. The trace uses
top-left 1024 × 768 viewport pixels with exclusive right and bottom edges.
It measures the Workshop controls and selected empty slot, warning and
choices, both map captions, city navigation and project captions, every
waiting row, and both picker grids and footers. Each point observes all
seven factions, their units, bases and energy, and all eight city queues.
The case covers one retired design in two cities in a single paused turn.
Waiting-order promotion on later turns and creation of a replacement design
are separate behaviors.

## Re-record

Use the original assets, Wine and Windows Python helper from the
[stock case](design-workshop-trace.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-two-base-retirement.json \
  --command 'python3 tools/behavior-tests/ui/workshop_two_base_retirement_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-two-base-retirement-raw' \
  --output /tmp/smac-workshop-two-base-retirement-observations.json --timeout 590 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_two_base_retirement.py'
```
