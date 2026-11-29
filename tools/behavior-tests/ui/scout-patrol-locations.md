# Original Scout Patrol movement and preview

The original Alien Crossfire case uses the seeded arid map and the first Gaian
Scout Patrol. The observer opens the Action menu and clicks Patrol at its
painted location. A left-button drag projects tile (19,67) to (17,65) and
shows a green route preview with the Scout still selected on the starting tile.

Releasing the mouse moves the Scout one tile to (18,66). Three successive
Turn Complete actions take it to the far endpoint in MY2102, through (18,66)
on the return leg in MY2103, and back to (19,67) in MY2104. The native order
field is 24 during each moving leg and 0 at both endpoints. The ordinary turn
advance makes the Scout start its return even after the endpoint readback of 0.

The trace records the Action menu, measured arrow and endpoints, viewport HUD,
native camera and selection, and all seven players' units, cities and diplomacy.
Viewport rectangles use half-open coordinates at 1024×768. The unscaled camera
projection does not replace the separately recorded native actor tiles.
Waypoints, enemy interruptions and later patrol cycles remain open.

[Case](cases/scout-patrol-locations.json) ·
[Record](observations/smacx-gog-2.0-scout-patrol-locations.json)
