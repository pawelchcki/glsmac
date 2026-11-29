# Original Workshop Upgrade treasury shortfall with waiting production

This Alien Crossfire case pairs with the
[funded bulk Upgrade](design-workshop-queued-upgrade.md). It uses the same
original executable, private arid map, Applied Physics and Industrial Base
starting prerequisites, and ordinary Laser Infantry production. The setup
omits the Gaian starting energy bonus and checks the original world and
14-credit treasury against the independently recorded
[individual Upgrade shortfall](design-workshop-individual-upgrade.md).

| Original action | Observation |
| --- | --- |
| Queue, Insert and OK | Active project slot 66 remains Laser Infantry. The saved waiting rows are Laser Infantry, Scout Patrol and Laser Infantry. |
| Workshop Upgrade | The Operations Director reports a cost of 40 credits to retrofit the Laser Infantry to Laser Squad and a reserve of 14 credits. The notice presents only OK. |
| Down, Enter and reopen | Down leaves the same notice visible. Enter returns to the selected Laser Infantry. Reopening Upgrade shows the same notice and one response. |
| Click OK, Done, and reopen the city and Queue | The Workshop still shows one active unit and three in production. Gaia's Landing keeps slot 66 as its active project and keeps all three waiting rows in order. The Queue picker still offers both Laser Infantry and Laser Squad. Unit 7 remains at home, the base stock is zero and the treasury stays at 14. |

The [case](cases/design-workshop-queued-upgrade-shortfall.json) and
[evidence](observations/smacx-gog-2.0-design-workshop-queued-upgrade-shortfall.json)
hold 23 checkpoints and 1,000 element rectangles across two independently
matching runs. The notice trace
measures the inset outline, caption, portrait frame, message lines, and the
single response and its label. The remaining checkpoints measure the exercised
Workshop, city and queue elements in the original 1024 × 768 viewport.
Each point preserves the observed world for all seven factions, energy
reserves and rival city queues. The case covers one active unit, one base, and
one already-prototyped target in MY2104.

## Re-record

Use the original assets, Wine and Windows Python helper from the
[stock case](design-workshop-trace.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-queued-upgrade-shortfall.json \
  --command 'python3 tools/behavior-tests/ui/workshop_queued_upgrade_shortfall_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-shortfall-raw' \
  --output /tmp/smac-workshop-shortfall-observations.json --timeout 550 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_queued_upgrade_shortfall.py'
```
