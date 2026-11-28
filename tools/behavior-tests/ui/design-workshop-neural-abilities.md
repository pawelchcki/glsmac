# Original Workshop two abilities after Neural Grafting

The original GOG Alien Crossfire 2.0 game uses the same seeded first city as
the [stock Special Ability case](design-workshop-special-locations.md).
The recorder adds the original `Neural` and `Integ` starting-tech tokens to
the private copied Gaian source, retaining Ecology. Native technology IDs
6, 37 and 52 confirm Centauri Ecology, Intellectual Integrity and Neural
Grafting. The game starts at MY2101 on the flat arid 40 × 80 map with seed 1.

| Control | Observed response |
| --- | --- |
| Open Special Ability 1 | The original lists No special ability, High Morale, and Non-Lethal Methods. The two abilities each display Cost 1. |
| Down, then Enter | High Morale enters the draft with native ability flags 16384. The displayed design quote is 8 minerals. |
| Open Special Ability 2 | The original lists No special ability and Non-Lethal Methods. High Morale is absent after selection in the first slot. |
| Down, then Cancel | The bright row moves to Non-Lethal Methods. Cancel keeps High Morale as the only draft ability. |
| Reopen, Down, then Enter | Both abilities appear in the draft. The flags become 4210688, the quote is 16 minerals, and slot 64 has no active design. |
| Reopen Special Ability 2, then Escape | The visible highlight returns to No special ability even though the second ability is still present in the draft. Escape keeps both flags. |
| Apply, Done, U, and select the design | Slot 64 appears as Trained Infantry. It carries both flags, raw cost 2 and a set native prototyped flag. Reselecting shows the same two ability cards and 16-mineral quote. |

Two independently matching original runs produce
[18 checkpoints](observations/smacx-gog-2.0-design-workshop-neural-abilities.json)
and 195 element bounds each. During capture the seven-faction world and
unrelated active prototype rows match their initial native reads. The
authored design stays unbuilt throughout.

Both dialogs use one measured outline, title, list frame, each row face,
row label and cost, and OK and Cancel. The first outline is
`[199,315,825,454]` and the second is `[199,325,825,445]`.
The Workshop view measures both cards, each heading line, the ability name
and accompanying glyph extents, preview name and mineral quote. Locations
use unscaled 1024 × 768 viewport pixels with a top-left origin and exclusive
right and bottom edges. Raw screenshots stay private.

The trace covers one Infantry draft and two researched abilities. Other
ability combinations, chassis, removing a chosen ability, production, and
persistence to disk remain open.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-neural-abilities.json \
  --command 'python3 -m ui.workshop_neural_abilities_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-neural-raw' \
  --output /tmp/smac-workshop-neural-observations.json --timeout 330 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_neural_abilities.py'
```
