# Original first-city map native widget tree

The original starts the seeded Gaian/Citizen [opening fixture](../state_trace/ai-opening-contract.md).
The trace starts at the first-city map. It opens Audio/Visual Preferences with
Ctrl+I and Design Workshop with `u`, closing each with Escape. It then opens
Base Operations through the gameplay menu, Headquarters, and the report button,
and returns to the map with Escape. The observed all-player world is unchanged
through all seven checkpoints.

The recorder walks every child registered beneath the original map GUI's main
window and verifies the stored native parent link for every edge. The map
root has ten direct children, including the separately verified Preferences,
Workshop, and Base Operations roots. Each widget's normalized ID is either a
verified role or an ordinal based on the first slot where its native identity
was seen in this run. Ordinal IDs remain stable when the registry reorders.
Native addresses stay in private process reads.

The `widgets` catalog gives each entry's parent, native kind where verified,
and fixed logical rectangles in first-observation order. Each checkpoint's
`registry_order` lists current registrations in depth-first order. A widget's
current native slot is its zero-based index among entries with the same parent.
Workshop moves from slot five to zero when opened and to one after Escape.
Preferences also reorders its own children. This evidence records registration
order. Painter order and z-order remain unresolved.

Each `local_bounds` rectangle is half-open `[left, top, right, bottom]`. Child
coordinates use the parent's top-left origin. The map root uses the unscaled
1024 × 768 viewport's top-left origin. `viewport_bounds` adds ancestor origins
without applying clipping. The map root's logical bounds are `[0, 0, 1024, 555]`.
The Base Operations root extends one pixel below that logical edge.

The `locally_visible` list reflects each registered widget's own native bit.
`subtree_visible` additionally requires every observed ancestor to be visible.
The trace retains 81 registered entries through Preferences and Workshop. It
records 92 with Base Operations open and 90 after Escape. That report registers
11 entries on the observed open transition and releases two on close. A removed
registration alone gives no evidence of object destruction. The visibility
counts across the seven checkpoints are 2, 30, 2, 9, 2, 7, and 2. Screenshot
checks independently read the map or report label and compare rendered bounds
against 14 Preferences buttons and seven Workshop buttons when open.

The scope is one registered native subtree in a stock first-city game.
Additional top-level roots, clipping, focus, painted map overlays, individual
checkbox marks, inline text, Workshop picker cells, and activity between
settled checkpoints are outside this case. Other traces cover
[Preferences](preferences-widget-tree.md), [Workshop](design-workshop-widget-tree.md),
and [Base Operations](../state_trace/base-operations-locations.md) in more detail.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record` with `ui/cases/map-widget-tree.json`. The reference
command uses `-m ui.map_widget_tree_original`, the installed original assets,
and a private new `--artifacts` directory. Two independent runs must agree.
