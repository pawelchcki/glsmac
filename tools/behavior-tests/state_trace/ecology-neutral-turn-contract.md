# Original neutral Mind Worm movement after the Gaia's Landing outbreak

The original GOG Alien Crossfire 2.0 run first reproduces the
[recorded Gaia's Landing outbreak](ecology-outbreak-contract.md). The settled
MY2102 world and all 14 birth-route events match the independent positive
reference, including neutral Fungal Tower slot 7 and Mind Worms slot 8 on
`(20,62)`. The only input changes are the declared original outbreak setup.
After birth, actual Hold and Turn Complete advance two ordinary rounds.

| Original checkpoint | Fungal Tower | Mind Worms | Worm movement spent |
| --- | --- | --- | --- |
| MY2102 after outbreak | (20,62) | (20,62) | 0 |
| MY2103 after neutral phase | (20,62) | (21,61) | 3 |
| MY2104 after neutral phase | (20,62) | (22,60) | 3 |

Movement spent is read in original thirds. At the beginning of both neutral
phases, the Worms have zero spent, and the original alien-action routine
enters and returns while the unit still occupies its prior tile. The return
leaves native order 88 and result 0. The watched original coordinate stores
then move the unit, including temporary negative coordinates while removing
and placing the record. At the first coordinate store, the native spent
counter already reads 3. The faction-zero phase returns with order 0 and
with a valid destination that matches the independent settled check.

The Fungal Tower stays at `(20,62)` with zero movement spent and zero damage
at each neutral phase boundary. The watched alien-action call serviced the
Mind Worms. No scoped battle entry occurred during this trace. The observer
checks loaded call sites, event stacks and the exact position-writing
instruction addresses on the pinned executable. The native routines execute
under ordinary game control.

## Locations and checkpoints

All three checkpoints retain the human and six rival factions, resource and
research state, all nine vehicles including the two native-life units, and
seven bases. The tile census records the marked fungus and occupied Tower
tile, plus the Worms destination and former tile. The later destinations are
visible to native slot 0. Their visibility masks omit the Gaian bit.

The original settled HUD still shows `XENOFUNGUS` and `(20,62)` in both later
years. The record measures those labels, Mission Year, and Turn Complete in
the 1024×768 viewport. Coordinates for the actual Worms and Tower are native
world tiles. Live sprites, movement sound, time between writes, combat,
route-scoring internals, or a more general rule for Tower orders remain open.

## Re-record

From `tools/behavior-tests`, supply the private original installation, Wine
11.20, Windows Python 3.11.9, and existing Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ecology-neutral-turn.json \
  --output /tmp/ecology-neutral-turn.json --repeat 2 --jobs 2 --timeout 420 \
  --command "python -m state_trace.ecology_neutral_turn_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ecology-neutral-turn-private"
python -m unittest test_ecology_neutral_turn_reference
```

The case needs two fresh matching original runs. The asset-free tests verify
the reference links, native call order, world locations and measured HUD.
