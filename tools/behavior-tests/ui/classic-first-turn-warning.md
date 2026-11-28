# Classic original turn confirmation and first advance

The [case](cases/classic-first-turn-warning.json) uses the separate supported
GOG classic `terran.exe` and repeats the entire independently recorded
[classic landing prefix](classic-landing-locations.md). The starting Scout
still displays one move and no orders.

Clicking Turn Complete opens the Operations Director warning. The original
highlights Cancel and Return acknowledges it. The original map returns at
MY2101. Reopening shows the same prompt and choices. Clicking Yes moves focus
to its row, and clicking OK advances the painted mission year to MY2102.
The resulting HUD again shows a Scout Patrol with one move and no orders.

The [recording](observations/smac-gog-classic-first-turn-warning.json) stores
six new checkpoints from two fresh original runs. It measures the warning's
frame, title, prompt lines, both choices and selection paint, acknowledgment,
Turn Complete control, campaign-year glyphs and Scout readouts. Measurements
use half-open 1024×768 viewport pixels. Native classic state, opponent actions,
the untouched map artwork and processing timings remain outside this case.

Run from the repository root with the [original capture environment](../README.md#capture-or-compare-with-the-original).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-first-turn-warning.json \
  --command 'python3 tools/behavior-tests/ui/classic_first_turn_warning_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-turn' \
  --output /tmp/smac-gog-classic-first-turn-warning.json \
  --timeout 385 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, run `python3 -m unittest test_classic_first_turn_warning`
to check the recorded evidence without original assets.
