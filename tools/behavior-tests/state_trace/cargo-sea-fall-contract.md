# Falling sea under a loaded Transport

This original-only pair follows the seeded Citizen Gaian coastal start in
the GOG SMACX 2.0 executable. The original Workshop produces the Transport
in MY2102, using the previously recorded private starting technology and
near-complete mineral fixtures. The player boards a Scout with the original
Sentry/Board command, then moves east to the shelf at (21,67). The original
Transport HUD shows CARGO: 1/2. The player puts the Transport on Hold.

Both cases then declare one contour change from 50 to 59 under the
stationary stack, retaining its live water band. Both declare pending sea
delta -1, schedule step 1 and threshold 20. Only initial progress differs,
18 in the control and 19 in the due case. Both take the actual original
turn to MY2103. The staged fields read back before the input. Current sea
level, live unit records and game instructions retain their original
values during staging.

The original schedule check and progress store occur in both runs. In the
due case, the original global climate call begins with sea index -1 and
with the selected shelf still in water band 2. Its scoped vehicle removal
call takes Transport slot 7. Upon that call's return, slot 7 is gone and
the Scout survives at (21,67) with order 0, from order 1 on entry. The
Scout's signed transport word still reads 7 in the removal return, warning,
settled map and clicked shore checkpoints. This word describes the raw
field at those checkpoints. Later reuse of the slot or interpretation by
other code remains unobserved.

By the climate return, this shelf alone has become land. The Chief
Planetologist's notice follows; the player clicks the measured OK. The
control retains both units, Scout order 1 and a water tile. The same
map click in both runs centers the camera on (21,67). The control shows
OCEAN SHELF, DEPTH: 38M, ENDANGERED and the Scout's SENTRY/BOARD glyphs.
The falling case shows ELEV: 10M, FLAT & ARID and NO ORDERS. Both display
SCOUT PATROL, the coordinates and MISSION YEAR 2103. The control's native
unit selection stays [0,-1] even though its HUD paints Scout information.
The falling case has [1,0] at the settled and clicked checkpoints.

Each checkpoint records all seven factions, bases, research, treasuries,
units and the 1,600-tile projected census. The settled paired projections
differ at the removed Transport, the Scout order, the emerged shore and
one raw terrain bit at Gaia's Landing. The meaning of the city bit remains
outside the observation. All measured bounds are half-open viewport
pixels at 1024×768. Original world coordinates, climate index, countdown
and order codes use native units. Native hooks establish call order during
the positive branch. They do not measure elapsed time.

## Re-record

From tools/behavior-tests, use the licensed original installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/cargo-sea-fall.json \
  --output /tmp/cargo-sea-fall.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.cargo_sea_fall_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/cargo-sea-fall-private"
python -m unittest test_cargo_sea_fall_reference
```

Original binaries, raw event logs and frames stay private.
