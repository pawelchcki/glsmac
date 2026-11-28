# Original Design Workshop retirement trace

The case uses the same [declared Applied Physics input](design-workshop-creation.md)
and seeded MY2101 Gaian world. It applies the original Laser Squad draft,
then exercises both branches of the original Workshop's Retire dialog for
that newly created design. The fixture never builds a unit from it.

| Control | Observed result |
| --- | --- |
| U, then Apply | The original game creates the active Laser Squad in slot 64. |
| Retire, then Enter | The Chief Engineer opens the retirement dialog with “Never mind” highlighted. Enter keeps slot 64 active. |
| Retire again, then Down | The dialog opens on “Never mind” again. Down moves the visible highlight to the retirement choice. The design stays active. |
| Enter | The game removes the design from the active prototype table and returns to the Workshop. Slot 64 becomes a new eight-mineral Hand Weapons draft. |
| Done, then U | The game closes and opens the Workshop. Slot 64 is again available for a draft, and the 16-mineral Laser draft has no active prototype record. |
| Escape | The game returns to the map with the prototype still absent. |

The [inputs](cases/design-workshop-retirement.json) and
[evidence](observations/smacx-gog-2.0-design-workshop-retirement.json) bind
11 checkpoints from two independently matching original sessions. Each point
checks the seven-faction turn, roster, base, unit and research projection.
At the confirmation checkpoints the observer cross-checks the original modal
scalar, rendered dialog caption, text, and selection colors. The active
prototype table is read separately. Raw screenshots remain private.

This records retirement of an unbuilt design. Unit disbanding, production
queues, Obsolete, upgrades, and save/load for retired designs remain outside
the trace.

## Re-record

Use the same Wine, Windows Python helper and assets described by the
[stock case](design-workshop-trace.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-retirement.json \
  --command 'python3 tools/behavior-tests/ui/workshop_retirement_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-retirement-raw' \
  --output /tmp/smac-workshop-retirement-observations.json --timeout 220
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_retirement_trace.py'
```
