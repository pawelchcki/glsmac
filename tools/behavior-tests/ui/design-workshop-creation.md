# Original Design Workshop prototype creation trace

This case uses the same [seeded Gaian startup](design-workshop-trace.md) with
one private input change. In the copied Gaian faction text, the original
starting-technology token `Ecology` is replaced with `Physic`. Before the
first Workshop control, the native human technology list must contain ID 3
(Applied Physics) and no other technology. The recorder hashes both versions
of the input text.

The first Workshop draft already mounts Laser and displays a Laser Squad
quote of 16 minerals. The visible weapon picker labels three cells. Compared
with the [stock capture](observations/smacx-gog-2.0-design-workshop.json), the
Laser cell gains a label and the Terraforming Unit cell loses its label.
Choosing Laser leaves the still-unapplied draft unchanged.

Apply creates a single active Gaian design in slot 64. Its native name is
Laser Squad, its weapon ID is 1, and its prototyped flag is clear.
The prototype table's raw cost field is 2, and the Workshop
independently displays 16 minerals. Done returns to the map. Reopening puts
the next draft in slot 65 with Hand Weapons and a quote of 8. Slot 64 remains
active after Done, reopening and Escape.

All eight checkpoints observe all seven factions and verify that the
recorded roster, units, bases, and research fields stay unchanged. The test
captures Workshop creation and persistence in the same running game.
Production, prototyping through production, persistence to disk, rename,
retirement, obsolescence, upgrade, other components, audio and animation
remain outside these cases.

## Re-record

Use the same Wine, Windows Python helper and host dependencies as the
[stock case](design-workshop-trace.md). The
[input](cases/design-workshop-creation.json) and
[evidence](observations/smacx-gog-2.0-design-workshop-creation.json) are separate
from its stock records.

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-creation.json \
  --command 'python3 tools/behavior-tests/ui/workshop_creation_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-creation-raw' \
  --output /tmp/smac-workshop-creation-observations.json --timeout 220
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_creation_trace.py'
```
