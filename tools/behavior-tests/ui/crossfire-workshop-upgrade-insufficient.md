# Original Alien Crossfire compact Workshop Upgrade shortfall

The [case](cases/crossfire-workshop-upgrade-insufficient.json) pairs the original
[pinned 800×600 Workshop Upgrade](crossfire-workshop-upgrade.md) with the Gaian
source profile from the [1024×768 original shortfall](design-workshop-queued-upgrade-shortfall.md).
The copied faction source provides Applied Physics and Industrial Base and omits
the funded case's 100-credit opening bonus. The source hashes, map, original
executable and Wine version match the prior observations.

The original repeats the funded case's normal controls through Laser Infantry
production and selection in the Workshop. The shared declared mineral fixture
sets the confirmed Laser Infantry project's stock from 13 to 15. One real Hold
advances MY2101 to MY2102, completes unit 7 and leaves zero minerals. All 17
native setup checkpoints match the funded route after accounting for the
100-credit difference. The low-credit treasury is 11 at the opening and 12
after production. The original source and destination designs are Laser Infantry
slot 66 and Laser Squad slot 65.

| Original control | Observed result |
| --- | --- |
| Upgrade | Operations Director reports a 40-credit cost and 12 available. The notice has one painted OK button. |
| Down and Return | Down preserves the notice and its single response. Return dismisses it and restores the selected 16-mineral Laser Infantry draft. |
| Upgrade again and click OK | The same notice reopens. Clicking the measured OK button returns to Laser Infantry. The original keeps every treasury, saved design, unit, base and queue unchanged. |
| Done and reopen the city's Change picker | Gaia's Landing still produces Laser Infantry at zero stock. The original picker still offers both Laser Infantry and Laser Squad, with Laser Infantry selected. Unit 7 retains owner 1, home base 0 and tile (19, 67). |

The [reference trace](observations/smacx-gog-2.0-crossfire-workshop-upgrade-insufficient.json)
captures 11 checkpoints across two matching runs. It measures the actual
physical 800×600 viewport with exclusive right and bottom edges. The notice
exterior is `[133, 195, 667, 404]` and the inset is `[140, 202, 660, 399]`.
The OK control is `[152, 369, 646, 389]`. It also records the heading,
illustration frame, each message line, OK glyphs, Workshop controls, and
the tested production choices. The large original notice corroborates the
closing parentheses occasionally misread by compact OCR. The control surfaces
are measured after parking the real pointer outside the dialog. This case
covers a single eligible unit and an empty waiting queue. Hover animation,
audio and other treasury levels are outside its scope.

## Re-record

Use the original assets, Wine and Windows Python helper described by the
[original Workshop case](design-workshop-trace.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-workshop-upgrade-insufficient.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_workshop_upgrade_insufficient_original.py --assets /path/to/original --wine /path/to/wine --artifacts /tmp/smac-compact-workshop-shortfall-raw' \
  --output /tmp/smac-compact-workshop-shortfall.json --repeat 2 --jobs 1 --timeout 600
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_workshop_upgrade_insufficient.py'
```
