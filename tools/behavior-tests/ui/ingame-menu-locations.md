# Original gameplay menu locations

The trace opens the first-city Menu in the stock Gaian/Citizen
[opening fixture](../state_trace/ai-opening-contract.md). It clicks every
visible top-level category in order. It clicks outside the child, then
closes the parent with the Menu button. Two independent Alien Crossfire 2.0 runs
under Wine 11.20 agree at all 13 checkpoints. The observer guards the
original parsed state of all seven factions, units and bases while the
menu selection changes.

All nine top-level rows have a painted face and glyph bounds. In each
child menu the recorder measures the palette plate from continuous
horizontal spans in the original screenshot. Every visually observed
row occupies one 20-pixel slot, including blanks. The trace measures the
full glyph rectangle for each labeled row and a separate right-side
glyph rectangle where an observed wide gap divides the text. It records
light and dark ink independently without treating shade alone as proof
of command eligibility. Labels come from the existing original map
menu OCR reader.

| Category | Child plate bounds | Slots |
| --- | --- | ---: |
| Game | [140, 362, 421, 662] | 15 |
| HQ | [140, 380, 423, 740] | 18 |
| Network | [140, 398, 396, 598] | 10 |
| Map | [140, 1, 453, 481] | 24 |
| Action | [140, 1, 418, 461] | 23 |
| Terraform | [140, 1, 450, 481] | 24 |
| Scenario | [140, 1, 427, 681] | 34 |
| Edit Map | [140, 1, 475, 721] | 36 |
| Help | [140, 1, 416, 541] | 27 |

The child menus expose 211 slots total, including 170 labeled rows and
41 separators. There are 134 independently bounded right-side glyph
regions. Rectangles use unscaled top-left viewport pixels and exclude the
right and bottom edges. Clicking outside the Help child first returns to
the parent menu. The Menu button then returns to the map.

The scope covers the visible cascades in this one stock game context.
Individual command activation, shortcut transcription, hover timing,
other unit classes, alternate map and editor modes, and different viewport
sizes remain open. Raw captures stay outside the repository.

[Cases](cases/ingame-menu-locations.json) ·
[Original observations](observations/smacx-gog-2.0-ingame-menu-locations.json)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).
Set SMAC_UI_WINDOWS_PYTHON_ROOT to the Windows helper directory.

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/ingame-menu-locations.json \
  --command 'python3 tools/behavior-tests/ui/ingame_menu_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-ingame-menu-raw' \
  --output /tmp/smac-ingame-menu-locations.json --timeout 290 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_ingame_menu_locations.py
```
