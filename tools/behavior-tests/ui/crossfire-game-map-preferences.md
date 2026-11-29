# Original Alien Crossfire Game and Map Preferences at 800×600

Two fresh original Alien Crossfire runs at physical 800×600 agree at 21
checkpoints. Ctrl+P opens the Game tab labeled **Preferences**. A click
on **Map Preferences** switches the checkbox list inside the same
dialog. The current and maximum private X display dimensions are both
800×600. Every checkpoint preserves the observed seven-player MY2101
world. Any game sound goes to the private null sink.
[Small-display startup](crossfire-menu-viewport.md) ·
[Declared case](cases/crossfire-game-map-preferences.json) ·
[Original observation](observations/smacx-gog-2.0-crossfire-game-map-preferences.json)

## Drafts, Cancel, and OK

The initial committed settings are Pause at End off and Show Base Names
on. The first edit checks **Pause at end of turn.** under Game, switches
to Map, clears **Show base names.**, and switches back to Game. The first
checkbox remains checked while both original native values retain their
initial values. Cancel closes the shared dialog. Opening both tabs again
shows the initial values, and the two map captions remain visible.

A second edit clears the Map checkbox and checks the Game checkbox.
Clicking OK from Game commits both changes. The native Pause at End
bit becomes set and Show Base Names becomes clear. The original map
removes Gaia's Landing and its production caption. Reopening reads
the applied values on their respective tabs. Reversing both checkboxes
and clicking OK from Map restores both native values and both original
caption bounds. Escape closes the final reread of the restored dialog.

## Locations and limits

Each active tab records ten measured button faces and labels, eight
checkboxes and their label glyphs, the native selected tab and logical
checkbox-list bounds. Both tabs share the 800×600 Preferences window
bounds of `[50,0,828,390]`. The logical window extends past the right
of the physical viewport. The sampled top frame and every measured
control stay in the 800×600 viewport. The index contains 610 viewport
rectangles and 192 separate native logical rectangles across the route.
[800×600 Audio/Visual Preferences](crossfire-audio-visual-viewport.md) ·
[1024×768 native Preferences widget inventory](preferences-widget-tree.md)

Gaia's Landing paints at `[392,235,473,246]` and its **(Gov: Formers)**
caption at `[393,249,473,260]`. Each caption is measured in the original
unscaled viewport. Coordinates use the top-left origin and exclude the
right and bottom edges. The original native map still reports the same
units and city ownership and positions while the two captions are
hidden. The Classic Map Preferences trace records the separate edition's
eight Map choices and the corresponding base-name behavior.
[Original Classic Map Preferences](classic-map-preferences.md)

The trace checks the committed Pause at End bit during MY2101. A turn-end
prompt, cold-restart persistence, physical audio and the other
Preferences tabs are outside this scenario. Raw screenshots and seed
receipts stay private.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
including `SMAC_UI_WINDOWS_PYTHON_ROOT`. The private audio sink needs PipeWire,
WirePlumber, pactl and pacat.

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-game-map-preferences.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_game_map_preferences_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-game-map-800' \
  --output /tmp/smac-game-map-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_game_map_preferences.py'
```
