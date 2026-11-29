# Scout movement after the sea falls beneath its Transport

The seeded Citizen Gaian Coastal pair replays the original loaded-Transport
sea-fall fixture through its MY2103 shore inspection. Each new run must
match its complete frozen original prefix, including every all-player
checkpoint, the warning geometry and native events where present. The
original preparation builds and loads the ship, stages contour 59 and
a pending lowering, and differs only in schedule progress 18 or 19.
The follow-up adds one actual numeric keypad west command after the shore
inspection at (21,67).

When the sea falls, Scout slot 0 moves west over land to Gaia's Landing
at (19,67). Its spent movement rises from 0 to 3 thirds, its original
map selection changes from [1,0] to [0,-1] and its order remains 0.
The camera remains at (21,67). The raw signed transport field still
reads 7 at the city. No later slot reuse or command interpreting that
field is observed in this case. Across the measured terrain, the command
changes the vehicle-present bit at the origin and destination alone.
The original shore HUD retains its position, land and elevation readouts
and clears the selected unit glyphs. The measured viewport stores the
three readout regions checked for absence.

The below-threshold control still has Scout order 1 and a Transport
on Hold at (21,67). The same keypad input leaves the occupied shelf,
signed field, native camera/selection and measured Scout name, boarding
order and terrain HUD as observed before the input. Both branches retain
all faction, research, base and treasury samples and the 1,600-tile
projected census; the original move changes one unit and the two
occupancy bits within the falling branch. Viewport coordinates are
1024×768 pixels with half-open bounds and a top-left origin. Native tile
positions and movement thirds retain the original units.

## Re-record

From tools/behavior-tests, use a licensed GOG SMACX 2.0 installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/cargo-post-sea-fall.json \
  --output /tmp/cargo-post-sea-fall.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.cargo_post_sea_fall_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/cargo-post-sea-fall-private"
python -m unittest test_cargo_post_sea_fall_reference
```

Original binaries, raw events and screenshots remain private.
