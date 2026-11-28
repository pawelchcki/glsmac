# Original production of the recreated Laser Infantry

This Alien Crossfire case starts at the map return after
[recreating the retired Laser Infantry](design-workshop-retired-design-recreation.md).
The original preparation keeps slot 66 prototyped and available with a
16-mineral Workshop price and a stored cost of 2. The first city initially
holds one mineral and has Scout Patrol waiting behind Stockpile Energy.
The surviving Scout is on Hold, and the player has 115 credits. The case
replays the recorded preparation with the editor off during the transaction.
It adds no further fixture changes.

| Original action | Observation |
| --- | --- |
| Open Gaia's Landing, Change, select Laser Infantry and OK | The recreated slot 66 is a 2-1-1 offer at 15 turns. Confirming makes it the city's active project, keeps the one mineral, and leaves Scout Patrol waiting. |
| Hurry, decline, reopen | The Operations Director quotes 82 credits with 115 available. Default Enter preserves the native world, and the reopened quote restores the default Never Mind response. |
| Down and Enter | The purchase adds 15 minerals and leaves 33 credits. The city paints zero turns. Laser Infantry remains the active project. The unit appears only after advancing. |
| Turn Complete | In MY2106 the map selects a newly built Laser Infantry at its home, Gaia's Landing. The original creates it in runtime slot 7, which had been vacant since Retire. This observed transition takes one Turn Complete input and requires no prototype milestone dismissal. |
| Inspect the city and Change again | Scout Patrol has become the active project and the native waiting list is empty. The city retains one mineral, the treasury shows 35, and Laser Infantry remains a 15-turn offer. Its design table row retains its original values and flags. |

The original map reports the Laser Infantry build and says one item is
left in the production queue. At the same checkpoint, native state shows
Scout Patrol as active and zero waiting orders. Garden of Paradise remains
on Stockpile Energy with Scout Patrol and Laser Squad waiting.

The [case](cases/design-workshop-recreated-design-production.json) and
[evidence](observations/smacx-gog-2.0-design-workshop-recreated-design-production.json)
contain 16 checkpoints and 422 element rectangles from two matching original
runs. The trace measures
the production cards and focus, Hurry quote and choices, treasury and turn
readouts, queue rows, Turn Complete, production notice, and selected unit's
name, stats, home, movement, and order. Measurements use top-left 1024 × 768
viewport pixels with exclusive right and bottom edges. All seven factions,
their units, bases, and treasuries, and eight city queues are recorded.
The price is the original quote for this city, project and stock.

## Re-record

Use the original assets, Wine and Windows Python helper from the
[stock case](design-workshop-trace.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-recreated-design-production.json \
  --command 'python3 tools/behavior-tests/ui/workshop_recreated_design_production_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-recreated-design-production-raw' \
  --output /tmp/smac-recreated-design-production-observations.json --timeout 590 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_recreated_design_production.py'
```
