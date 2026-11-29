# Classic Scout movement and Set Home Base

Two fresh original Classic `terran.exe` runs under Wine 11.20
matched all 36 checkpoints.

The original begins with the verified two-city Gaian fixture. The
recorder reads a dry unmarked intermediate tile and a dry destination
with a visible coordinate. The Scenario Editor supplies a Colony Pod at the second
tile. The ordinary Activate and Build commands found Test Grove.
The recorder checks the actual selected tile coordinates during the
later movement and keeps those per-run coordinates private.
[Two-city fixture](classic-governor-base-scope.md),
[declared case](cases/classic-home-transfer.json),
[original observations](observations/smac-gog-classic-home-transfer.json).

With the editor off, the opening independent Scout uses the original
**Action → Set Home Base** at Gaia’s Landing. The unit HUD reads Gaia’s
Landing, and the base lists one supported Scout. Both cities are then
set to Formers with their Governors off. The original Preferences
control turns off tutorial messages before travel. The Scout takes
two ordinary moves. The first puts it on the intermediate field tile in MY2102,
where Action omits Set Home Base and shows Go to Home Base. The second
puts it at Test Grove in MY2103. Its HUD still gives Gaia’s Landing as
its home, and Action offers Set Home Base again.

The MY2103 before and after city panes show the same Scout stationed at
Test Grove. Choosing Set Home Base updates its home there without a
further move. Gaia’s Landing’s Forces Supported list loses its icon,
and Test Grove’s list gains one. Both cities show mineral consumption
**0**. The recorder compares the measured intake and stock before and
after in each city, corroborating the mineral grids against Base
Operations. Both cities retain their own intake and stock, and faction
treasury stays fixed during the exchange. Generated terrain can change
initial absolute values. In both captured games, mineral intake was
**2** in each city, and the private readbacks showed Gaia’s Landing at
**16/20** and Test Grove at **14/20** before and after rehoming.

| Original element | Measured viewport bounds |
| --- | --- |
| Set Home Base Action row | [140, 221, 418, 241] |
| Ctrl+H shortcut glyph | [365, 225, 405, 237] |
| Visible Action pane on field tile | [140, 1, 418, 441] |
| City mineral intake and consumption glyphs | [456, 355, 507, 364] |
| Base Operations rows, Gaia’s Landing / Test Grove | [193, 59, 831, 99] / [193, 98, 831, 141] |

Viewport bounds are half-open 1024×768 pixels from the top left. The
route records the source city, the intermediate tile and the target
city in move order. One of the two runs crossed the map’s horizontal
wrap on the second move. Absolute tile coordinates, starting landscapes,
exact mineral quantities, Scout icon bounds, and frames stay private.
Different travel directions
painted different Scout poses. The recorded support pane preserves
its measured frame and occupied slot, and the recorder requires the
same measured icon bounds before and after transfer within each run.
This evidence covers one Scout with zero
support consumption in both cities. Rehoming a unit that incurs a
mineral cost, other terrain, and later upkeep remain unobserved.
[Recorder](classic_home_transfer_original.py),
[evidence tests](../test_classic_home_transfer.py).

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-home-transfer.json \
  --command 'python3 tools/behavior-tests/ui/classic_home_transfer_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-home-transfer-raw' \
  --output /tmp/smac-gog-classic-home-transfer.json --timeout 560 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_home_transfer.py
```
