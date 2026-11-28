# Original Workshop Fusion Reactor first produced unit

The original GOG Alien Crossfire 2.0 game uses the
[observed Fusion Power fixture](design-workshop-fusion-reactor.md). The
private Gaian source adds `Fusion` while retaining Ecology, giving native
technology IDs 6 and 10. The game starts as the Gaians on Citizen difficulty,
with seed 1 and the 40 × 80 flat arid map.

| Checkpoint | Observed result |
| --- | --- |
| Workshop Reactor picker and Apply | Real Fission and Fusion selections change the draft's reactor from ID 1 to 2 and its quote from 8 to 24 minerals. Apply creates Scout Infantry in slot 64 with reactor ID 2, raw cost 3, and a set prototyped flag. |
| Base production Change and highlight | Gaia's Landing starts on Formers with 9 minerals. The visible highlight moves from Formers to Scout Infantry while the stored project remains Formers. The Scout Infantry cell shows `15 turns` and `1-1-1*2`. |
| Production OK | Stored project becomes 64, the stock stays at its natural 9 minerals, and the base panel shows Scout Infantry and `TURNS: 15`. |
| Hold and mineral fixture input | The original Scout receives Hold. After confirmation and closing the base, the recorder stages the confirmed project's mineral stock from 9 to 23 and reads it back. The complete observed world differs only in that stock between these two adjacent checkpoints. |
| Turn Complete into MY2102 | The original builds Scout Infantry. Runtime unit 7 links to design 64 with reactor ID 2 and home base 0, and appears at the same native tile as Gaia's Landing, `(19,67)`. The city retains project 64 and its stock drops to zero. |
| Completed map | The original selects unit 7 and displays `(1-1-1*2)`, Gaia's Landing as the home, and `Gaia's Landing builds Scout Infantry.` The original reaches the rendered map directly with modal state 0. The committed prototyped flag stays set through completion. |

The [recording](observations/smacx-gog-2.0-design-workshop-fusion-production.json)
contains 16 checkpoints and 98 measurements from each of two matching
independent original runs. The reader observes all seven factions,
their bases and units, and follows the finished unit's native prototype
ID into the same active table row that the Workshop committed. The HUD's
painted multiplier independently distinguishes the finished unit from
the existing Fission Scout Patrol. The original produces the unit through
Turn Complete after the declared mineral input.

The measured locations include Reactor card and picker elements, the
production picker highlight and design labels, the base project, and the
finished unit's name, stats, support text, tile coordinates, mission year,
and build notice. They use unscaled 1024 × 768 viewport pixels from an
upper-left origin with exclusive right and bottom edges. The native map
tile uses the game's tile coordinates. Raw screenshots stay private.

Natural multi-turn accumulation for this specific design, repeat production,
movement and combat of the finished unit, and additional Reactor types
remain outside this case.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-fusion-production.json \
  --command 'python3 -m ui.workshop_fusion_production_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-fusion-production-raw' \
  --output /tmp/smac-workshop-fusion-production-observations.json --timeout 350 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_fusion_production.py'
```
