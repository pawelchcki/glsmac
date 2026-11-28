# Classic Military Command Nexus

Classic `terran.exe` opens the **Gaian Security Nexus** through
**Menu → Headquarters → Military Command Nexus** at MY2101. The report
initially shows the Formers in production and the active Scout Patrol,
with neither row selected. Two fresh Wine 11.20 runs reproduce the Gaian
landing prefix and 12 new checkpoints.
[Landing](classic-landing-locations.md), [case](cases/classic-military-nexus.json),
[original evidence](observations/smac-gog-classic-military-nexus.json).

| Unit Types control | Label bounds | Visible rows | Active, production, lost |
| --- | --- | --- | --- |
| Land Units | [15, 602, 73, 611] | Scout Patrol | 1, 0, 0 |
| Naval Units | [15, 616, 76, 625] | Empty | 0, 0, 0 |
| Air Units | [14, 630, 61, 639] | Empty | 0, 0, 0 |
| Non-Combat Units | [15, 644, 115, 653] | Formers | 0, 1, 0 |
| All Units | [14, 662, 59, 671] | Formers, Scout Patrol | 1, 1, 0 |

Clicking Scout Patrol gives its row a green outline. Selecting Land moves
it to the first row with selection preserved. Switching through the empty
Naval and Air pages and the Formers-only Non-Combat page keeps the prior
Scout selection when All Units reappears. **Select All** highlights both
rows. **Cancel Orders** preserves this visible report with the opening
Scout already displaying No Orders. A double-click on Scout Patrol
returns to the Scout-only selection in the same report.

| Original control or row | Measured viewport bounds |
| --- | --- |
| HQ Military Command Nexus | [140, 620, 423, 640] |
| Formers row in All Units | [193, 31, 831, 72] |
| Scout Patrol row in All Units | [193, 74, 831, 115] |
| Select All | [788, 599, 1011, 619] |
| Automate Units | [788, 621, 1011, 641] |
| Cancel Orders | [788, 643, 1011, 663] |
| Datalinks / Close | [265, 510, 511, 530] / [513, 510, 759, 530] |

The evidence includes the HQ cascade, report panes and captions, both
unit rows with flags, visible sprite bounds, roles and all three count
columns, all five filter labels and tallies, the three automation buttons,
the two footer buttons, and all seven report icons. Filter bounds describe
the measured label glyphs. Coordinates use unscaled 1024×768 viewport
pixels, a top-left origin, and exclusive right and bottom edges.

Close restores the map at MY2101 with the Scout showing Moves 1 and
No Orders. Each fresh game checks the exact visible cash and tile panel
paint against its own starting map, keeping those variable readbacks
private. The route uses classic screen paint and ordinary inputs.
Automation, cancelling existing orders, Datalinks activation, other
factions, and later military activity remain open.
[Recorder](classic_military_nexus_original.py),
[evidence tests](../test_classic_military_nexus.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-military-nexus.json \
  --command 'python3 tools/behavior-tests/ui/classic_military_nexus_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-nexus-raw' \
  --output /tmp/smac-classic-military-nexus.json --timeout 355 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_military_nexus.py
```
