# Original Workshop Fusion Reactor selection and commit

The original GOG Alien Crossfire 2.0 game uses the seeded stock Gaian/Citizen
first city and a flat arid 40 × 80 map. The recorder adds the original
`Fusion` technology token to the private copy of the Gaian faction
source, retaining Ecology. The native technology list is IDs 6 and 10.
The [stock Reactor case](design-workshop-special-locations.md) stays available
for comparison.

| Control | Observed response |
| --- | --- |
| Open Workshop and its Reactor picker | The new Infantry/Hand Weapons draft defaults to Fusion Reactor, native ID 2. The picker shows four cells, with the Fission Plant and Fusion Reactor names, their illustrations, and Power 1 and Power 2 labels. The other two cells show silhouettes. |
| Click Fission Plant | The draft changes to reactor ID 1, Power 1, and a displayed cost of 8 minerals. |
| Reopen, hover Fusion Reactor, then Escape | Hover moves the bright border to Fusion. The draft stays on Fission, and Escape returns to the 8-mineral view. Reopening again restores the Fission highlight. |
| Click Fusion Reactor | The draft switches to ID 2 and Power 2. The preview changes from `1-1-1` to `1-1-1*2` and the quote to 24 minerals. Reopening the picker shows Fusion selected. |
| Apply, Done, U, and select the design | The native active table gains Scout Infantry at slot 64, with reactor ID 2, raw cost 3, and a set prototyped flag. Reselecting shows the same Power 2 card, preview, and 24-mineral quote. |

The [recording](observations/smacx-gog-2.0-design-workshop-fusion-reactor.json)
contains 16 checkpoints and 155 element measurements from each of two
independently matching runs. The observer reads the full design draft and
committed row, and verifies the seven-faction world and unrelated active
prototype rows at every step. The design stays unbuilt throughout.

Coordinates use the unscaled 1024 × 768 viewport with an upper-left origin
and exclusive right and bottom edges. The Reactor picker frame is
`[239,168,784,546]` and the Fusion cell is `[351,172,456,263]`. Both
available labels and power values have measured glyph rectangles. The
main Reactor card frame is `[675,172,780,263]` for both choices. The
cost, design stats, and prototype-complete label are measured separately.
Raw screenshots remain private.

This case covers one Infantry draft with Fission and Fusion. Other
reactors, chassis-dependent costs, production and persistence to disk
remain open.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-fusion-reactor.json \
  --command 'python3 -m ui.workshop_fusion_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-fusion-raw' \
  --output /tmp/smac-workshop-fusion-observations.json --timeout 325 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_fusion_reactor.py'
```
