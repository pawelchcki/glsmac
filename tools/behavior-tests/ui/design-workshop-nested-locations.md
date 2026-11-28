# Original Workshop Weapon picker, roster, and preset locations

The original executable runs the seeded Gaian/Citizen [opening fixture](../state_trace/ai-opening-contract.md).
This case opens the Workshop, enters its Weapon picker, clicks Hand Weapons,
and closes the Workshop. Native records guard the active modal and the complete
observed all-player world. The [native panel geometry trace](design-workshop-geometry.md)
continues to cover its own controls and is independent of this case.

Coordinates are pixels in the unscaled 1024 × 768 screenshot, with a top-left
origin, x right and y down. Bounds are `[left, top, right, bottom]` with exclusive
right and bottom edges. Rows and columns use zero-based screen order. The case
records ten roster cell frames and fourteen preset buttons at each open
checkpoint. `painted-control` uses button fill pixels and each preset name is read
from its rendered text by OCR. `painted-frame` uses the frame colors of the
roster cells. The picker checkpoint adds twenty cell frames as
`visible-painted-frame`. The bottom chrome overlays portions of the last picker
row, so those bounds use only surviving edge pixels. `glyph-pixels` describes the
observed title ink within an element where present. Highlight observations use
the brighter painted frame color.

Closed checkpoints have empty groups. The Weapon picker group exists during its
observed nested modal. The rectangles describe paint at the declared viewport,
with additional work required for native hit targets, hidden portions of clipped
cells, scrollbars, roster arrows, further picker pages, and other view sizes.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).
Record through `compare.py record` with `ui/cases/design-workshop-nested-locations.json`
and the reference command `-m ui.workshop_nested_locations_original`. Supply a
fresh private `--artifacts` path. Two independent matching runs are required.
