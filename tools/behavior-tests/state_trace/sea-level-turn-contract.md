# Original scheduled sea-level rise and three lowland tiles

The seeded original GOG Alien Crossfire 2.0 Gaians/Citizen opening uses a
40×80 private map. Three unoccupied land tiles beside Gaia's Landing use
declared contour 60 while the surrounding tiles use contour 64. The original
loads all 1,600 tiles as land at native sea level 0. At the held MY2101
checkpoint, both cases receive the same declared pending upward step,
increment 1 and threshold 20. One case starts schedule progress at 18 and the
other at 19. The recorder checks the exact native write. Original play
supplies sea level and changes to the loaded tile records.

One actual Turn Complete produces the following original observations.

| Checkpoint | Progress-18 control | Progress-19 rise |
| --- | --- | --- |
| After the native progress store | 19, pending +1 | 20, pending +1 |
| Native sea level after scheduling | 0 | 1 |
| Settled schedule | 19, pending +1 | 0, pending 0 |
| Native altitude bands | 1,600 in band 3 | 1,597 in band 3 and 3 in band 2 |
| HUD for tile (21,67) | Flat & Arid, Elev: 10m, Endangered | Ocean Shelf, Depth: 37m |

The original year has already advanced to MY2102 at the observed scheduling
edge, with active slot still 7. At the climate routine entry the native sea
level has advanced and the lowland tiles still have their land bytes. By
the matched return, (20,66), (21,67), and (20,68) have moved from band 3
to band 2, with contour 60 unchanged. Gaia's Landing remains on land at
(19,67). The original Chief Planetologist then presents the rising-sea
notice. The user acknowledges its actual OK control.

The record retains all seven factions, bases and units, resource and
research state, climate and schedule scalars, and the entire 1,600-tile
census hash and changed records. The terrain differences between the two
settled cases are the three lowland tiles. Gaia's Landing remains population
one and the worked mask is 3 after the rise versus 1 in the control. The
native jobs record shows one worker in the rise case and one specialist in
the control.

Measurements use 1024×768 viewport pixels for the notice caption, warning,
illustration frame and OK, plus the selected tile HUD words and year.
Native tile coordinates and contour and sea-level fields retain their
original units. The displayed elevation and depth are meters. A general
conversion formula, other coast shapes, falling seas, repeated rises and
submerged cities are outside this case.

## Re-record

From tools/behavior-tests, use the licensed original installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/sea-level-turn.json \
  --output /tmp/sea-level-turn.json --repeat 2 --jobs 2 --timeout 540 \
  --command "python -m state_trace.sea_level_turn_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/sea-level-turn-private"
python -m unittest test_sea_level_turn_reference
```

Original binaries, raw event logs and frames stay private.
