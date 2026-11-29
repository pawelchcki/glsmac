# Original Workshop Upgrade across two cities

This Alien Crossfire trace follows the original
[one-city bulk Upgrade](design-workshop-queued-upgrade.md) with a second
Gaian base and a second unit of the same source design. Both runs use the
same private arid map and Gaian source fixture with Applied Physics,
Industrial Base, and a 100-credit starting bonus. The original builds unit 7
at Gaia's Landing through ordinary turns before the two-city fixture begins.

The original Scenario Editor creates one Colony Pod at the selected tile
(23, 67). The normal Construct Base command consumes it and founds Garden of
Paradise. The base changes its active project to Laser Infantry through
Change and OK. The editor's Set Minerals Accumulated dialog changes the new
base's stock from 10 to 15. The editor is then deactivated. In MY2105 the
original fills the final mineral through its normal turn, consumes the stock,
and produces Laser Infantry unit 8 at Garden of Paradise. The original keeps
the editor-use mark as part of the recorded state.

| Original action | Observation |
| --- | --- |
| Queue and Insert | Gaia's Landing has Laser Infantry as the active project and waiting orders Laser Infantry, Scout Patrol, Laser Infantry. Garden of Paradise also produces Laser Infantry and has Scout Patrol, Laser Infantry, Laser Squad waiting. |
| Workshop Upgrade and default Enter | The original quotes 80 credits with 115 available. The Workshop shows two active units and five in production for Laser Infantry. Declining keeps the world, designs, and both queues unchanged. |
| Reopen, Down and Enter | The treasury falls to 35 credits. Units 7 and 8 retain their original locations and home bases and change from design slot 66 to slot 65. Both active projects and all three matching waiting references become Laser Squad. The Scout Patrol orders and the existing Laser Squad order retain their positions. Slot 66 leaves the active design table and both city pickers. |
| Done and reopen both cities | Garden of Paradise shows Scout Patrol, Laser Squad, Laser Squad. Gaia's Landing shows Laser Squad, Scout Patrol, Laser Squad. Immediately after confirming, the Workshop painted “2 active” and “1 in production” for Laser Squad. The trace preserves that readout and both actual city queues. |

The [case](cases/design-workshop-two-base-upgrade.json) and
[evidence](observations/smacx-gog-2.0-design-workshop-two-base-upgrade.json)
cover 36 checkpoints and 1,056 element rectangles from two matching original
runs. They measure the
queue rows, all production picker cells and footer controls, city navigation,
both city names and projects on the map, Workshop controls, quote choices,
and selected setup landmarks in the 1024 × 768 original viewport. Every point
records all seven factions, all observed units and bases, and every city
queue. Treasury amounts come from native state. In the map HUD transcript,
the OCR sometimes renders the Energy label as “ENEROY.” The unchanged-state checks compare both human bases and the six rival
bases across the quote and the paid upgrade. This scenario covers same-type
infantry and an already-prototyped destination under one faction. Additional
cities, unprototyped destinations, and production completion after the
upgrade remain outside its scope.

## Re-record

Use the original assets, Wine and Windows Python helper from the
[stock case](design-workshop-trace.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-two-base-upgrade.json \
  --command 'python3 tools/behavior-tests/ui/workshop_two_base_upgrade_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-two-base-upgrade-raw' \
  --output /tmp/smac-workshop-two-base-upgrade-observations.json --timeout 590 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_two_base_upgrade.py'
```
