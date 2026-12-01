# Original Classic saved map at 800×600

Each fresh run creates the actual Classic Conquer scenario save through the
[verified 1024×768 save route](classic-conquer-save-resume.md). The run then
loads the same bytes into a separate pinned Classic process running at 800×600.
The original launcher focuses Load Game and the actual selector highlights
TRACE.SAV. The source and target save bytes stay private and unchanged.

At 800×600 the loaded map shows MY2169, 91 energy and the selected Unity
Rover at (28,22). The trace measures the unit, tile, occupants and campaign
panes, the smaller central pane, visible controls, minimap paint, and the
Bunker 118 city caption and project. Z moves the caption from
`[498,183,559,192]` to `[530,185,591,194]`. X restores the city labels
and HUD controls. The measured minimap water paint finishes one pixel
inward at its left and bottom edges. The native positions of all six
cities and nine units remain fixed through both zoom changes.

An ordinary west input spends the Unity Rover's saved move, taking it to
(26,22). The Scout Patrol becomes selected. The trace retains all seven
native player slots through each map action and keeps native actor tiles
separate from the measured 800×600 viewport rectangles.

[Case](cases/classic-map-viewport.json) ·
[Observations](observations/smac-gog-classic-map-viewport.json)
