# Original Workshop Chassis and Armor picker locations

This [recording](observations/smacx-gog-2.0-design-workshop-component-locations.json)
extends the [Weapon picker](design-workshop-nested-locations.md) trace. It uses the
same Gaian/Citizen first-city fixture with seed 1 and the original unscaled
1024 × 768 viewport. Coordinates start at the upper left. Right and bottom
edges in `[left, top, right, bottom]` are exclusive.

Both pickers show a shared painted exterior from `[239,168,784,546]`,
measured from the visible top stroke and both side strokes. The Workshop
chrome overlaps the lower edge. The visible component cells have complete
frame strokes above it.

| Picker | Visible cells by row | Visible title and metric |
| --- | --- | --- |
| Chassis | 5, 4 | `INFANTRY`, `Land`, `1` |
| Armor | 5, 5, 4 | `NO ARMOR`, `Shielding`, `1` |

Each cell has measured frame bounds. The selected options' title, metric
caption and numeral have independent glyph bounds. The trace also measures
the stable silhouettes of the thirteen unlabelled Armor options. Chassis
artwork varies between captures and remains an animation coverage gap.

The first cell opens with a bright outline. Moving the pointer into the
second cell moves the bright outline and leaves the native draft on the
first component. Escape dismisses the picker and leaves the Workshop open.
Reopening restores the initial highlight and all measured geometry. The
observer verifies that the prototype table and the observed world for all
seven factions are unchanged throughout. The six open-picker checkpoints
contain 132 element measurements in each of two independent matching runs.

The case covers the starting component set. Additional technology, naming
of the unlabelled options, activating those options, invisible hit targets,
and other resolutions remain open. Original screenshots stay in the private
capture directory.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-component-locations.json \
  --command 'python3 -m ui.workshop_component_locations_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-component-location-raw' \
  --output /tmp/smac-workshop-component-location-observations.json --timeout 300 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_component_locations.py'
```
