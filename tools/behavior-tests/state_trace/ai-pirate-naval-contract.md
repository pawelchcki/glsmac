# Original Pirates Transport Foil choice and production

The GOG SMACX 2.0 original runs the Citizen Gaian opening on the [coastal ridge map](ai-rival-founding.md) with RNG seed 1. The declared roster input replaces the Peacekeepers with the stock Nautilus Pirates in slot 7. The original loads the Pirates' own faction source. Their starting technologies, units and early production choices come from that game setup.

The original starts Pirates base slot 6 at ocean shelf tile `(2,76)` with a Sea Escape Pod and Unity Gunship. By MY2102 the Pod is absent and a second Pirates base occupies ocean shelf tile `(37,75)`. The first two checkpoints capture that inventory change. The native watch begins after that first opponent round.

The Pirate capital has Scout Patrol project `2` with 8 minerals at settled MY2102. In the next original AI turn the selector returns Transport Foil project `3` at 1 mineral stock, and the queue-change routine commits that value. The starting Gunship makes four full placements with native movement spent measured in thirds.

| Unity Gunship water position | Movement spent in thirds |
| --- | ---: |
| `(2,76)` on action entry | 0 |
| `(1,75)` | 3 |
| `(1,73)` | 6 |
| `(1,71)` | 9 |
| `(0,72)` | 12 |

After the natural MY2103 selection, the fixture holds Gaian units and changes only the already queued Pirate capital's mineral stock from 1 to 29. It preserves the original project and reads back the complete observed state. The original then runs its ordinary turn. The observer pairs the vehicle creation call with its native return. It reads the returned design, owner, home base, placement and initial movement, then follows the built Foil's native AI actions through settled MY2104. The original appends Transport Foil slot 8 at `(2,76)` with 2 minerals left in the base and home slot 6. In its first AI action, the Foil stays on that tile while movement spent rises from `0` to `9` and order code changes from `0` to `2`. The second action changes order code to `24` while leaving the measured position and spent movement unchanged.

Two longer unmodified openings reached Transport Foil construction but differed in the late all-player census. The existing Gunship was observed at `(2,74)` with damage 4 or `(2,60)` with damage 0 at MY2112. Morgan's research target also differed at MY2113. The bounded mineral input allows the verified production and initial action to be reproduced earlier while preserving the natural project selection prefix. The longer campaign remains open for repeat-backed coverage.

Each of the six checkpoints includes the complete seven-faction roster, research, all base and unit positions, and loaded sea-hull definitions. Full ship placement tiles bind to the independently read native shelf terrain at the corresponding settled year. Transient negative coordinate components are retained as native relocation state. Rendered ship paint bounds, internal path scoring, cargo behavior and the Sea Escape Pod's internal founding order remain open.

From `tools/behavior-tests`, use two isolated original runs with Windows Python and the pinned executable. Keep private game files, screenshots and raw artifacts outside the checkout.

```sh
export SMAC_UI_WINDOWS_PYTHON_ROOT=/path/to/windows-python
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-pirate-naval.json \
  --command 'python -m state_trace.ai_pirate_naval_original --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/original-pirate-naval' \
  --repeat 2 --timeout 480 --output /tmp/ai-pirate-naval-observations.json
```

[Case](cases/ai-pirate-naval.json) · [Recorded original observations](observations/smacx-gog-2.0-ai-pirate-naval.json)
