# Original scheduled sea-level fall and emergence of three shelf tiles

This complements the [scheduled sea-level rise](sea-level-turn-contract.md)
using the seeded GOG Alien Crossfire 2.0 Gaians/Citizen opening. A private
40×80 map prepares three unoccupied shelf tiles at (20,66), (21,67), and
(20,68) with contour 59. The original loads them in altitude band 2 at
native sea level 0 and loads the remaining 1,597 tiles in band 3.
Gaia's Landing at (19,67) starts on land at contour 64.

Both cases receive the same declared pending downward step, progress
increment 1 and threshold 20. The control begins at progress 18 and the
crossing case at 19. The recorder verifies the prepared schedule. Original
play supplies the sea-level change and the native computation of world
terrain. A single actual Turn Complete advances the scenario to MY2102.

| Checkpoint | Progress-18 control | Progress-19 fall |
| --- | --- | --- |
| After native progress store | 19, pending −1 | 20, pending −1 |
| Settled native sea level | 0 | −1 |
| Settled schedule | 19, pending −1 | 0, pending 0 |
| Native altitude bands | 3 in band 2 and 1,597 in band 3 | 1,600 in band 3 |
| HUD for tile (21,67) | Ocean Shelf, Depth: 38m, Endangered | Flat & Arid, Elev: 10m |

At the verified original climate entry, the former shelf still has its
water native bytes after the sea-level write. By the paired climate return,
all three shelf tiles have become land with their contour unchanged. The
original Chief Planetologist then presents the falling-sea notice and the
user clicks its actual OK. The control does not enter these observed
climate and notice call edges.

The record retains all seven factions, bases and units, research and
resources, the schedule fields and the 1,600-tile census hash and changed
records. The settled worlds differ at the three prepared tiles. Gaia's
Landing stays population one and retains its contour and mineral stock.
Its worked mask changes from 3 in the control to 1 after the fall,
its one worker is replaced by a specialist, and stored nutrients are 1
after the fall compared with 2 in the control.

Measurements use 1024×768 viewport pixels for the notice caption, message,
illustration frame and OK, plus the selected tile HUD and mission year.
Native tile coordinates, contour values and sea-level index retain their
original units. The displayed elevation and depth are meters. The Endangered
label is the exact control readout. Repeated coastline changes, ships on
emerging land and the general display conversion remain outside this case.

## Re-record

From tools/behavior-tests, use the licensed original installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/sea-level-fall.json \
  --output /tmp/sea-level-fall.json --repeat 2 --jobs 2 --timeout 540 \
  --command "python -m state_trace.sea_level_fall_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/sea-level-fall-private"
python -m unittest test_sea_level_fall_reference
```

Original binaries, raw event logs and frames stay private.
