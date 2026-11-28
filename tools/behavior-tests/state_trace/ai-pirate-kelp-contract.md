# Original Pirate Sea Former Kelp Farm construction

The original GOG SMACX 2.0 game runs the Gaians/Citizen opening with seed 1 on the [coastal shelf and Pirates roster fixture](ai-pirate-naval-contract.md). The private Pirates source adds a starting Sea Formers, native design `4`, and Centauri Ecology. The stock Sea Former definition stays in use. The human player holds its units and uses End Turn. Movement, assignment and work come from ordinary original AI execution.

The source-granted Pirate Sea Former starts at the ocean base at `(2,76)` in native slot `6`. An original AI action writes navigation order `24` at the base. Its return places the Sea Former at `(2,78)` with three movement thirds spent. An additional action at that tile writes order `4` and enters the terrain-work routine with action ID `0` and mode `1`. The loaded original table identifies action `0` as Farm on land and Kelp Farm at sea, with item bit `0x8000`. The observer also reads the Sea Former's Foil chassis and its native sea domain from the original definitions.

| Native turn processed | Work counter before → after | Tile items at work return |
| --- | --- | --- |
| MY2101 → MY2102 | 0 → 2 | `0x101002` |
| MY2102 → MY2103 | 2 → 4 | `0x101002` |
| MY2103 → MY2104 | 4 → 6 | `0x101002` |
| MY2104 → MY2105 | 6 → 0 | `0x109002` |

The original keeps the Sea Former on `(2,78)` across all four work turns. Its movement-spent field reaches `12` thirds by each work return. The final call clears the order, resets the work counter, adds only the shared Farm/Kelp bit and returns `1`. Independent map reads confirm that the final improvement is on Pirates-owned shelf terrain at altitude code `2` and contour `50`. The city and work tile have distinct native positions. The first sail is observed at action boundaries.

Five checkpoints retain all seven factions, their research, and every unit and base. The native tile samples include territory ownership, visibility and placement flags. Rendered Kelp bounds, intermediate sailing stores, alternative ocean improvements and comparative AI scoring remain open.

From `tools/behavior-tests`, use the pinned original executable under Wine and the supported Windows Python. Keep raw debugger artifacts, game files and screenshots outside the checkout.

```sh
export SMAC_UI_WINDOWS_PYTHON_ROOT=/path/to/windows-python
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-pirate-kelp.json \
  --command 'python -m state_trace.ai_pirate_kelp_original --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/original-pirate-kelp' \
  --repeat 2 --timeout 480 --output /tmp/ai-pirate-kelp-observations.json
```

[Case](cases/ai-pirate-kelp.json) · [Recorded original observations](observations/smacx-gog-2.0-ai-pirate-kelp.json)
