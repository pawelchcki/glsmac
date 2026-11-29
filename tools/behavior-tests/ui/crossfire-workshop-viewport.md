# Original Alien Crossfire Workshop at 800×600

The pinned original starts in the seeded seven-player Gaian opening on
a physical 800×600 display. Two independent sessions reproduce eleven
checkpoints. U opens the Workshop and its first tour. Continue exposes
the preview and the full roster. The Weapon picker opens from its
component card, Escape returns to the draft, and reopening exposes the
same initial selection. Every checkpoint checks the original actors and
installed prototype entries.
[Declared case](cases/crossfire-workshop-viewport.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-workshop-viewport.json)

At this size, the native Workshop window occupies `[104,0,727,387]`.
The original registered tree gives the parent, child order, visibility,
local rectangles and translated native client rectangles. Six cards,
seven actions, the preview, roster, preset controls, tutorial and the
picker's visible card regions have independently measured paint. Native
geometry and measured pixels retain their respective coordinate spaces.
Paint uses the top-left viewport origin with exclusive right and bottom
edges. The index includes 731 viewport rectangles, 234 native client
rectangles, 234 local rectangles and fourteen native actor points.

The original picker displays twenty card regions. It initially highlights
Hand Weapons, and moving the pointer to the fourth row and third column
highlights Colony Module. Clicking that actual location changes the
native weapon value from 0 to 17 and shows Colony Pod at 24 minerals. The
initial Scout Infantry quote is 8 minerals. Cancel returns to the map.
Reopening restores the default Scout Infantry draft, and Done closes the
Workshop. Other component pickers, prototype production and animation
remain outside this route.
[Original 800×600 Classic Workshop](classic-workshop-viewport.md) ·
[Original Alien Crossfire native Workshop geometry](design-workshop-geometry.md)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
including `SMAC_UI_WINDOWS_PYTHON_ROOT`.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-workshop-viewport.json \
  --command 'python3 -m ui.crossfire_workshop_viewport_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-compact-workshop' \
  --output /tmp/smac-compact-workshop.json --timeout 600 --repeat 2 --jobs 1
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_workshop_viewport.py'
```
