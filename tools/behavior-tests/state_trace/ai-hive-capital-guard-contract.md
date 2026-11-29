# Original Hive capital guard response to Vendetta

The seeded original Citizen Gaian opening uses the stock seven factions and
the 40×80 flat-arid map. The human keeps its Scout on Hold at Gaia's Landing
(19,67). Both cases stage the already identified Commlink bit at 0x8 in
each directed Gaian–Hive status word. The Vendetta case adds bit 0x10,
so the two words read 0x18. The fixture reads back both words and compares
all other relationship words and the starting world. Unit locations, bases,
visibility and the starting queue are common to both cases. The player
then takes one ordinary original turn using the measured Turn Complete
control.

Both cases enter and return from the verified Hive production call at its
capital (1,3). The Scout Patrol queue initially has five minerals and
returns with six and the same project. In the Commlink-only case the
original rival project selector then returns Colony Pod and the paired
commit changes the queue. The Scout action starts at (1,3) and returns
with the unit at (3,3), order 0 and three movement thirds spent.

In the Vendetta case the scoped selector and commit do not occur for
the Hive during the recorded round. The Scout action returns with the
Scout still on the capital tile, order 2 and three movement thirds spent.
The next human checkpoint retains these outcomes and the unreplaced
Scout Patrol queue. Each original call is tied to its verified original
caller and matching stack. The record describes the result under this
one relationship change. The order-write instruction, decision scores
and reasons for skipping the selector remain outside the observation.

The all-player comparison also observes University-owned technology IDs
[2,3] with Commlink alone and [0,2] with Vendetta. The source of that
difference is unobserved in this route. All seven factions, cities,
units, research, treasuries, directed status words and the 1,600-tile
projected census are retained. The Hive actors stay outside Gaian
visibility at the sampled checkpoints. Their positions and occupancy
are measured natively. The separately measured original viewport
records Gaia's Landing, Turn Complete and the Mission Year glyphs in
1024×768 pixels with half-open bounds and a top-left origin.

## Re-record

From tools/behavior-tests, use a licensed GOG SMACX 2.0 installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-capital-guard.json \
  --output /tmp/ai-hive-capital-guard.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_hive_capital_guard_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-capital-guard-private"
python -m unittest test_ai_hive_capital_guard_reference
```

Original binaries, raw events and screenshots stay private.
