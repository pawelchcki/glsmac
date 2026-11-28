# Original lower HUD native widget tree

The original starts the seeded Gaian/Citizen [opening fixture](../state_trace/ai-opening-contract.md).
The trace observes the first-city map with its World Map displayed, clicks
Detail Map, then clicks World Map to restore it. The observed all-player
world, active Scout selection, energy and gameplay modal state stay constant.

The lower HUD has its own top-level native window. Its child registry contains
92 direct children and 97 entries in all, including the root. The recorder
checks every stored parent link. All 97 entries retain their parents and logical
rectangles during the map-display change. A normalized role identifies verified
controls and map views. Each other identity uses the first slot in which the
same original object appeared in the capture. Native pointers stay private.

The `widgets` catalog gives each registered entry's normalized parent and its
local and viewport rectangles. Viewport units are unscaled pixels in a
1024 × 768 viewport with a top-left origin. Rectangles use half-open `[left,
top, right, bottom]` edges. The root's viewport rectangle is `[0, 511,
1024, 768]`. A child's viewport rectangle adds the parent origins to its local
coordinates. Three retained invisible entries extend below the viewport after
translation. The record preserves those logical coordinates without clipping.
Each checkpoint includes the full current registry in depth-first order. The
current slot is the zero-based position among siblings within that order.

Each checkpoint has eight entries visible within the subtree. The local bit
and the bit combined with ancestor visibility have separate lists. World Map
and Detail Map share native viewport bounds `[780, 599, 1019, 718]` and remain
registered as siblings. The selected surface becomes the first registered
child and its visibility bit is set. Restoring World Map restores its visible
surface while leaving changes in registry order. The capture does not assign
painter order or clipping semantics.

The menu, commlink, `M`, `I`, and two map-view buttons have independent
screenshot measurements that match their native rectangles. Detail Map grid
paint fills the measured logical rectangle. The World Map's white viewport
frame occupies a smaller rectangle inside its native surface. The frame
measurement follows the continuous upper and left strokes so the map button
tooltip cannot add unrelated white pixels when World Map is restored. Turn Complete
text and its outline are recorded from paint. This case establishes no
individual registered widget for that control or the painted Scout and tile
panes. The [painted HUD trace](map-hud-locations.md) measures those panes and the
Scout Hold overlay. The [map GUI trace](map-widget-tree.md) covers the separate
upper map window and its modal children.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record` with `ui/cases/lower-hud-widget-tree.json`. The reference
command uses `-m ui.lower_hud_widget_tree_original` and a private
`--artifacts` directory. Two independent runs must agree.
