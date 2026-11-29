# Original Hive capital Scout reinforcement

The original Citizen Gaian opening reproduces the frozen
[Applied Physics campaign](ai-university-physics-completion-contract.md)
through MY2105, including the bilateral Vendetta fixture. The measured
MY2104 map still has the resident Scout holding the Hive capital.
The player acts through the actual Hold and Turn Complete route.
The Hive produces and dispatches both Scouts during the same ordinary
native MY2104 owner turn.

The original capital enters production with Scout Patrol and eight stored
minerals. The scoped vehicle creation call sees seven live units and
zero stored minerals. The paired return appends Scout slot 7 at the
capital (1,3), with order and spent movement zero and home base slot 1.
The capital production call returns code 0 with Colony Pod queued and
zero stored minerals. The trace retains these observed stock values
and the queue head at each call edge.

At faction dispatch, both the new and resident Scouts read order 24
with zero spent movement. The original first dispatch calls the new
Scout before the resident. Each paired action returns at (1,3) with
order 2 and three movement thirds spent. The settled MY2105 all-player
world retains both at the capital. The sources of order 24, the
capital re-selection logic and the time spent in each call remain
outside this bounded observation.

The watcher verifies the original loaded production, allocation and
vehicle-action call addresses, active owner and matching stacks.
Every settled player, city, unit, research and treasury projection is
retained with per-entity native position and visibility and the
1,600-tile census. The Hive Scout tiles are outside Gaian visibility
at both checkpoints. The visible original Gaian map supplies the
measured Gaia's Landing, Turn Complete and Mission Year glyphs in
1024×768 top-left pixels with half-open bounds.

## Re-record

From tools/behavior-tests, use a licensed GOG SMACX 2.0 installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-reinforcement.json \
  --output /tmp/ai-hive-reinforcement.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_hive_reinforcement_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-reinforcement-private"
python -m unittest test_ai_hive_reinforcement_reference
```

Original binaries, raw events and screenshots stay private.
