# Original right-click Drop Pods range

The original GOG Alien Crossfire game starts with the stock seven factions on the seed-1 arid map. A private copied Gaian faction source provides Mind/Machine Interface. The original Workshop applies Drop Scout Infantry at slot 65. The original Scenario Editor places that unit in Gaia's Landing and assigns its home. The editor is turned off before any airdrop order.

The trace uses the original right-click Airdrop Here menu. The nine-square attempt shows the eight-square Operations Director restriction. The next click is eight squares from the base and lands at (27,59). A second right-click airdrop in the same mission year lands at (24,62). A subsequent normal southeast step lands at (25,63). The final original stock Scout menu is also sampled. Its Move Cursor to Here command independently verifies the first target's actual native map coordinate.

Locations use the 1024×768 original viewport and exclusive lower-right coordinates. The comparisons preserve all seven players and record the selected actor, coordinates, home and damage counters, and local visibility masks. The observation is specific to the original right-click order on these targets and to the original Scenario Editor placement. Other order entry points and orbital insertion are separate cases.


| Original right-click input | Native result |
| --- | --- |
| Nine squares to (28, 58) | Eight-square limit warning, position unchanged |
| Eight squares to (27, 59) | Lands with damage 2 and no movement spent |
| Another drop to (24, 62) in MY2101 | Lands with damage 4 and no movement spent |
| Normal southeast move | Moves to (25, 63) and spends three movement thirds |

The Workshop design uses ability bit 16 and costs sixteen minerals. The
original turn still shows one ground move after each drop. The stock
Scout's right-click list omits Airdrop Here. Two fresh runs repeat all
22 measured checkpoints and 518 viewport locations.
[Case](cases/design-workshop-drop-pods-range.json) ·
[Original observations](observations/smacx-gog-2.0-design-workshop-drop-pods-range.json) ·
[Evidence tests](../test_workshop_drop_pods_range.py)

## Repeat the capture

Use the original installation, Wine and Windows Python helper from the
[original AI capture setup](ai-opening-contract.md#capture).

~~~sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/design-workshop-drop-pods-range.json \
  --command 'python3 tools/behavior-tests/state_trace/workshop_drop_pods_range_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-drop-pods-raw' \
  --output /tmp/smacx-gog-2.0-design-workshop-drop-pods-range.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_workshop_drop_pods_range.py
~~~
