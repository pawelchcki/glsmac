# Original Workshop recreation after two-city Retire

This Alien Crossfire case verifies every preparation checkpoint from the
[original two-city Retire](design-workshop-two-base-retirement.md) and starts
from its final map in MY2105. At that point, the two Laser Infantry units,
their active build projects and three matching waiting orders are gone.
Both cities are stockpiling energy and retain their unrelated waiting rows.
The recreation uses the original Workshop and city controls with the editor
off and the same declared map and faction inputs.

| Original action | Observation |
| --- | --- |
| Reopen Workshop | The original highlights slot #3, native slot 66, and previews Scout Infantry at 8 minerals. The retired Laser Infantry row is still absent. |
| Open Weapon and select Laser | The draft in slot 66 becomes a 2-1-1 Laser Infantry preview priced at 16 minerals. The original design table still has no active slot-66 row. |
| Apply | Slot 66 returns with the same name, chassis, weapon, armor, reactor, ability flags and native stored cost of 2 as before Retire. The design is already prototyped and available. The Workshop still quotes 16 minerals. |
| Done, reopen, select the restored card, then Cancel | The initial draft advances to slot #4, native slot 67. Selecting the restored card returns to slot 66 and the same price. Leaving the reopened Workshop preserves the committed design. |
| Reopen both city queues | Gaia's Landing and Garden of Paradise both offer Laser Infantry at 16 turns with 2-1-1 statistics. The other offers retain their order. Selecting the card in Garden highlights it, and Cancel leaves the queue unchanged. |

The [case](cases/design-workshop-retired-design-recreation.json) and
[evidence](observations/smacx-gog-2.0-design-workshop-retired-design-recreation.json)
contain 15 checkpoints and 775 element rectangles from two matching original
runs. They measure the
Workshop controls and roster, Weapon picker and labels, draft prices, both
city waiting panes and production pickers, and both map project captions.
The recorded coordinates use top-left 1024 × 768 viewport pixels with
exclusive right and bottom edges.

Both cities keep Stockpile Energy as the active project. Gaia's Landing keeps
waiting Scout Patrol, and Garden of Paradise keeps Scout Patrol followed by
Laser Squad. Credits stay at 115. The trace checks all seven factions,
all surviving units and bases, and all eight city queues. The original
runs stay in MY2105, so this case observes availability through the city
pickers before a replacement unit enters production.

## Re-record

Use the original assets, Wine and Windows Python helper from the
[stock case](design-workshop-trace.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-retired-design-recreation.json \
  --command 'python3 tools/behavior-tests/ui/workshop_retired_design_recreation_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-retired-design-recreation-raw' \
  --output /tmp/smac-workshop-retired-design-recreation-observations.json --timeout 590 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_retired_design_recreation.py'
```
