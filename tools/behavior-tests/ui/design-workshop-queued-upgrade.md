# Original Workshop Upgrade with waiting production

This Alien Crossfire case starts from the independently recorded
[Laser Infantry birth](design-workshop-upgrade.md) at Gaia's Landing in MY2104.
The copied Gaian faction source grants Applied Physics, Industrial Base and a
100-energy starting bonus. A private arid map and ordinary production reproduce
Gaian unit 7 at its home base, with 114 credits in the treasury. The case checks
the original build, map and source hashes and compares the starting world,
treasury, city and selected unit with that earlier recording.

| Original action | Observation |
| --- | --- |
| Queue, Insert, OK | The city keeps Laser Infantry slot 66 as the active project. Its waiting rows contain Laser Infantry, Scout Patrol and Laser Infantry in that order. |
| Upgrade, default Enter | The Operations Director quotes 40 energy credits to retrofit one built 2-1-1 Laser Infantry into an existing 2-2-1 Laser Squad. The dialog shows 114 available. Declining preserves the unit, project, queue, design table and treasury. Reopening returns to the default decline choice. |
| Down, Enter | The city switches to slot 65 and both queued references to slot 66 become slot 65 in place. Scout Patrol stays between them. Unit 7 keeps its identity, owner, home, coordinates and other observed unit fields. The treasury changes from 114 to 74, minerals stay at zero, and slot 66 leaves the design table and the reopened queue picker. |
| Done and reopen city | The city paints Laser Squad as the current project and in the first and third waiting rows. The Workshop itself had painted “1 active” and “0 in production” immediately after the upgrade. Both readouts are preserved at their respective checkpoints. |
| Hold, Turn Complete and confirm research | The original presents the Research Priorities prompt with Explore checked. After confirming, MY2105 retains the active Laser Squad and all three waiting rows. The base now holds one mineral, the treasury has 75 credits, and unit 7 remains on Hold at Gaia's Landing. |

The [case](cases/design-workshop-queued-upgrade.json) and
[evidence](observations/smacx-gog-2.0-design-workshop-queued-upgrade.json) contain
30 checkpoints and 1,160 element rectangles from two independently matching
original runs. Locations cover
the exercised Production Queue, its six native-backed footer controls, the
stored rows, Workshop controls and usage readout, the quote and the intervening
research-priority dialog. Map checkpoints identify the city, project, unit,
year and treasury. Coordinates describe the original rendered 1024 × 768
viewport with exclusive right and bottom edges.

Every checkpoint collects all seven factions, their bases and units, their
energy reserves and the six rival city queues present in this fixture.
The trace covers one home base, one active source unit and one already
prototyped destination. It records the first ordinary turn after the upgrade.
Completion and promotion of a waiting order would require a longer run.
Classic-edition behavior and a retrofit to an unprototyped target are outside
this route.

## Re-record

Use the original assets, Wine and Windows Python helper from the
[stock case](design-workshop-trace.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-queued-upgrade.json \
  --command 'python3 tools/behavior-tests/ui/workshop_queued_upgrade_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-queued-upgrade-raw' \
  --output /tmp/smac-workshop-queued-upgrade-observations.json --timeout 550 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_queued_upgrade.py'
```
