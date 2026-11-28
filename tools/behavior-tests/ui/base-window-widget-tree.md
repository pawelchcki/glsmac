# Original first-city native widget locations

Two fresh original Alien Crossfire sessions open the seeded Gaian first
city, open Change Production, cancel it, and close the city. Each
checkpoint checks the observed all-player world, the active Formers
project and the empty production queue. The upper city window is
registered under the native map parent throughout the route.

| Original view | Registered city nodes | Named controls independently cross-checked against paint |
| --- | ---: | ---: |
| Initial map | 14 | 0 |
| City | 14 | 12 |
| Choose Production | 20 | 4 |
| City after Cancel | 19 | 12 |
| Map after closing city | 19 | 0 |

The city root has viewport bounds `[149,65,907,555]`. The production
picker's local rectangle is `[0,0,758,490]`, translating to the city
rectangle. Its four footer controls register in native order and match
the actual painted Help, Workshop, OK and Cancel buttons. The other
registration added while the picker is open is locally hidden. The
picker stays registered after Cancel but becomes hidden, so its four
locally visible buttons become effectively hidden through their parent.
Closing the city also hides its subtree.

The twelve city observations cover the visible governor controls and
arrows, three resource tabs, Rename and OK. Five governor faces paint
inside their native rectangles by one pixel on each side. The four
picker buttons, the arrows and the other measured city controls match
exact native bounds. Rectangles use half-open 1024 × 768 viewport
pixels from the top-left. Lower city HUD, picker cards and tooltips have
separate location records. Unknown control purposes, stacking, clipping
and later base contexts remain open.

[Declared input](cases/base-window-widget-tree.json) ·
[Original observations](observations/smacx-gog-2.0-base-window-widget-tree.json) ·
[First-city paint](first-city-locations.md) · [Production picker paint](choose-production-locations.md)
