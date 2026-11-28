# Original Workshop Needlejet and trained aircraft design

The original GOG Alien Crossfire 2.0 game starts as Gaians at Citizen
difficulty on the seeded 40 × 80 flat arid map. The recorder adds
`DocAir` and `Integ` to the private copy of the starting Gaian bonuses,
retaining Ecology. The native technology list confirms IDs 6, 37 and 39.
The starting active table contains Gun Needlejet in slot 64.

| Control | Observed response |
| --- | --- |
| Open Workshop and Chassis | The empty slot 65 draft opens as Gun Tactical, with Needlejet chassis ID 5 and Air Superiority flags 32. The Chassis picker shows nine cells. Infantry displays Land 1, and Needlejet displays Air 8. |
| Choose Infantry, hover Needlejet, Escape | The draft changes to Infantry ID 0 and an 8-mineral quote. Hovering Needlejet changes the painted border. Escape preserves the Infantry selection. |
| Reopen and choose Needlejet | Needlejet restores the 24-mineral quote and the `<1>-1-8 SAM` preview. Clicking the adjacent unlabelled Chassis cell closes the picker and keeps Needlejet selected. |
| Open Ability 1, Down twice, Enter | The picker shows No special ability, Air Superiority and High Morale. The latter two each display Cost 1. Enter applies High Morale to the draft, changing its flags to 16384 and its preview to `1-1-10 TRAINED`. The 24-mineral quote persists. |
| Apply, Done, reopen, and select the design | The active table gains Trained Gun Needlejet in slot 65, chassis 5, Hand Weapons 0, armor 0, Fission 1, flags 16384, raw cost 3 and a set prototyped flag. Selecting the new design after reopening reproduces its cards, quote and stats. |

The [recording](observations/smacx-gog-2.0-design-workshop-needlejet.json)
contains 20 checkpoints and 234 measured elements from each of two
independent matching runs. The observer compares the projected world for
all seven factions and the existing active design rows throughout. The
new design stays unbuilt.

The trace measures all nine visible Chassis frames and the names and
movement glyphs of the two labelled options. The Needlejet cell occupies
`[243,266,348,357]`, with its label, Air and 8 independently measured.
The ability dialog outline is `[199,315,825,454]`, with three painted
choices, labels, costs and controls. The Workshop view separately measures
its Chassis and Ability cards, preview and cost. Bounds use unscaled
1024 × 768 viewport pixels from the upper left, with exclusive right and
bottom edges. Original screenshots remain private.

Other aircraft, production, launch, fuel behavior, air combat and disk
persistence remain outside this trace.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-needlejet.json \
  --command 'python3 -m ui.workshop_needlejet_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-needlejet-raw' \
  --output /tmp/smac-needlejet-observations.json --timeout 355 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_needlejet.py'
```
