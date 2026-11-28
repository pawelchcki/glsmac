# Original University Recycling Tanks installation

The GOG SMACX 2.0 original follows the [natural University Recycling Tanks selection](ai-facility-production-contract.md) on the 40×80 farm/resource map with seed 1, Citizen difficulty, and the stock seven factions. At settled MY2113 the University already has Recycling Tanks queued with 1 mineral and no installed Tanks. The fixture holds the Gaian units and changes only University Base's stored minerals from 1 to 35. It reads back the original state, then uses End Turn. The captured write is a declared input. The facility, queue, production, treasury, and intake effects are observed from original execution.

The target is University Base, owner slot 3 and native base slot 2, at map tile `(12,8)`. The original game definition identifies installed facility ID `3` and queue project `-3` as Recycling Tanks. The normalized trace retains the tile location and city identity. The original completes the project on the AI turn with no facility dialog in the declared Gaian UI route. The capture has world coordinates for the affected base and supplies no painted facility bounds.

| Original production edge | Queue | Whole minerals stored | Installed facility byte | Nutrient, mineral, energy intake |
| --- | --- | ---: | ---: | --- |
| Entry after the declared input | Recycling Tanks | 35 | 2 | 5, 3, 2 |
| Native cost check | Recycling Tanks | 38 | 2 | 5, 3, 2 |
| Native mineral debit | Recycling Tanks | 2 | 2 | 5, 3, 2 |
| Native installation store | Recycling Tanks | 2 | 10 | 5, 3, 2 |
| Project selection return | Recycling Tanks | 2 | 10 | 6, 4, 3 |
| Queue change return | Colony Pod | 2 | 10 | 6, 4, 3 |

The original compares available stock with 36 required minerals after collecting the 3-mineral surplus, then subtracts 36. The observed facility write sets bit 3 in the first installed-facility byte. The native project selector returns original project ID `0`, Colony Pod. The original forwards it to the queue-change call, which leaves 2 minerals in the base. The University energy treasury stays at zero from production entry through return. The whole-turn checkpoints retain the treasury of all seven factions and the independent settled city intake. The new intake totals are first sampled at the selector return. The exact internal instructions that update intake and the AI's project scoring remain open.

The fixture has five checkpoints across original first city, the natural MY2113 queue, human Hold, mineral input readback, and the normal MY2114 result. Each retains all players, bases, units, research and treasury balances. The natural MY2114 capture independently retains unbuilt Tanks with 4 minerals. This scoped installation needs only a declared stock change. A natural installation later in that reference campaign remains open.

From `tools/behavior-tests`, run two fresh original games in isolated Wine prefixes. Keep the original game files and raw artifacts private.

```sh
export SMAC_UI_WINDOWS_PYTHON_ROOT=/path/to/windows-python
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-facility-completion.json \
  --command 'python -m state_trace.ai_facility_completion_original --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/original-ai-facility-installation' \
  --repeat 2 --timeout 480 --output /tmp/ai-facility-completion-observations.json
```

[Case](cases/ai-facility-completion.json) · [Recorded original observations](observations/smacx-gog-2.0-ai-facility-completion.json)
