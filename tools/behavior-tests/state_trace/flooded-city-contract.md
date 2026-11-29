# Original flooded Gaia's Landing with and without a Pressure Dome

This follows the [original scheduled sea rise](sea-level-turn-contract.md)
into an occupied city. The seeded GOG Alien Crossfire 2.0 Gaians/Citizen
opening uses the 40×80 map. After Hold, the declared fixture prepares
Gaia's Landing at (19,67) with population 6, 16 stored nutrients and
land contour 60. It also prepares the previously established upward sea
step at progress 19 of 20. The sole difference between the two prepared
worlds is an already installed Pressure Dome in one city. The other city
has Headquarters alone. Native readback verifies the input fields.

One actual Turn Complete advances to MY2102 and raises native sea level
from 0 to 1. The only land-to-water tile in either case is Gaia's Landing.
Its contour remains 60. The city survives and retains its Scout Patrol in
both cases. The original city transition depends on its installed facility.

| Observed checkpoint | Emergency Dome case | Preinstalled Dome case |
| --- | --- | --- |
| Population before the native climate call | 6 | 6 |
| Population at native climate return | 3 | 6 |
| Facility at native climate return | Actual emergency Pressure Dome installed | Existing Pressure Dome |
| Population after city upkeep | 3 | 6 |
| Stored nutrients after city upkeep | 13 | 7 |
| Stored minerals after city upkeep | 11 | 11 |

The emergency case watches the verified original population write,
followed by the original installation call for facility 26 at base slot 0.
The Dome bit changes at the matched installation return. The observed
Gaian submerged-base counter then reads 1. At the later climate return it
reads 0 and the native center is now in water band 2. The preinstalled case
retains population 6 through the same climate and notice edges without
these intermediate casualty and installation events.

Both cases show the Chief Planetologist's global sea-rise warning. After
the actual OK, the map HUD shows Ocean Shelf and Depth: 13m at (19,67).
The original city panel shows Pressure Dome and respectively three or six
painted specialist portraits. Its nutrient intake and consumption reads
003-006 or 003-012. The record keeps all seven factions, bases and units
and their locations, the 1,600-tile census hash, and changed records.
Viewport rectangles use 1024×768 pixels. Native tile coordinates and
contours retain their original units.

The bounded route observes an occupied city that survives and receives an
emergency Dome. Population-loss ranges, city destruction, other garrisons,
and a full warning inventory outside this route remain open.

## Re-record

From tools/behavior-tests, use the original installation, Wine 11.20,
Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/flooded-city.json \
  --output /tmp/flooded-city.json --repeat 2 --jobs 2 --timeout 540 \
  --command "python -m state_trace.flooded_city_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/flooded-city-private"
python -m unittest test_flooded_city_reference
```

Original binaries, raw event logs and frames stay private.
