# Classic Gaian Base Operations Status

The original classic `terran.exe` route starts from the Gaian landing at
MY2101. Its real Menu and Headquarters cascade open Base Operations
Status with Production and Governor active and Gaia's Landing unselected.
[Landing](classic-landing-locations.md), [case](cases/classic-base-operations.json),
[original evidence](observations/smac-gog-classic-base-operations.json).

Governor **Select All** gives Gaia's Landing a bright green row outline.
The Base Locator draws its white rectangle when the selected city row is
clicked separately. Citizens replaces the Formers project with a citizen
portrait, and Garrison shows the starting Scout sprite. Best Bases keeps
Garrison active and lists Gaia's Landing in all eight categories. Clicking
Governor and Production returns to the same selected city and Formers
project.

Double-clicking the row opens the original first-use City Tour for Gaia's
Landing. The guide's Close button exposes the city's Resources view and
Formers project. Escape restores the selected Base Operations report.
Report Close returns to the map at MY2101.

| Original element | Measured viewport bounds |
| --- | --- |
| HQ Base Operations Status | [140, 560, 423, 580] |
| Production, Citizens, Garrison | [193, 31, 403, 51], [405, 31, 617, 51], [619, 31, 831, 51] |
| Gaia's Landing row | [193, 59, 831, 99] |
| Governor, Best Bases | [13, 576, 123, 596], [125, 576, 236, 596] |
| Select All | [13, 602, 236, 622] |
| Base Locator map | [784, 595, 1015, 723] |
| City Tour Close | [327, 725, 624, 745] |
| Base Operations Close | [513, 510, 759, 530] |

The evidence measures the HQ cascade, report panes and five tabs, seven
Governor controls, eight ranked categories and values, one visible city
row and its three tab-specific drawings, summary, Base Locator frame,
seven report icons, footer, and the scoped city views and visible
controls. Bounds use the unscaled 1024×768 viewport with a top-left
origin and exclusive right and bottom edges.

Two fresh Wine 11.20 runs match the landing prefix and all 13 normalized
checkpoints. Both runs preserve the visible Formers mineral stock and
turn count, with cost 20, and the energy reserve before and after the
route. The report's reserve value and both visible energy readouts agree
within each run. The generated map and values can vary between games.
The recorder keeps terrain bounds, the exact white rectangle, numeric
readings and turn-count glyph hashes in private artifacts. It checks that
the count's paint and the locator rectangle persist within each run. The evidence
comes from classic screen paint. The other Governor commands, Datalinks,
other report icons, additional cities, opponents' state, and turn
advancement remain outside the exercised route.
[Recorder](classic_base_operations_original.py),
[evidence tests](../test_classic_base_operations.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-base-operations.json \
  --command 'python3 tools/behavior-tests/ui/classic_base_operations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-base-ops-raw' \
  --output /tmp/smac-classic-base-operations.json --timeout 350 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_base_operations.py
```
