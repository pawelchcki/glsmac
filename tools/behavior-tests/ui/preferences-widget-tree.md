# Original Preferences native widget tree

The original starts the seeded Gaian/Citizen [opening fixture](../state_trace/ai-opening-contract.md).
The capture observes the initialized Preferences subtree, opens Audio/Visual
Preferences with Ctrl+I, closes it with Escape, then repeats both actions.
Each checkpoint checks that the complete all-player game world is unchanged.

The observer reads the `Win` child array and count from the original process.
It follows all entries, including those whose local visibility bit is off,
and checks each child's stored parent link. The Preferences root is the
boundary of this subtree. `parent` refers to the normalized identity within
that boundary and is null for the root. Within each parent, `registry_index`
is the zero-based slot in the native child array. The output visits entries
in depth-first registry order. The trace makes no claim about paint order or
z-order. Identities describe known Preferences members and their roles in this
fixture. The reader also supports an ordinal identity for an unlabeled native
child when used with another original subtree.

`local_visible` records the native window's own visibility bit.
`subtree_visible` combines this bit with those of all observed ancestors.
The root and its 34 registered descendants are retained across Escape.
The open checkpoints have 28 entries visible within the subtree and the closed
checkpoints have zero. Local child bits can remain set after the modal closes.
The seven registered checkbox-list windows all retain bounds, while only the
Audio/Visual list has an active visibility bit in the open checkpoints.

Rectangles use `[left, top, right, bottom]` with exclusive right and bottom
edges. A child's `local_bounds` uses its parent's top-left origin. The root's
`local_bounds` is relative to the 1024 × 768 game viewport. `viewport_bounds`
adds the ancestor origins to express each registered widget in the unscaled
viewport pixel space, with x pointing right and y pointing down. At both open
checkpoints, independent screenshot measurements recognize 14 visible buttons
and agree with their translated native rectangles. Each volume scrollbar also
registers two nested window children, with the right arrow before the left in
this native array. These arrow rectangles are native measurements.

This subtree covers the registered native children at five settled checkpoints.
Checkbox marks and labels, slider thumbs, decorative drawing, clipping,
focus, overlapping siblings, other interface roots and intermediate lifecycle
frames remain outside this evidence. The optional native lifetime hooks are
separate diagnostics for constructor/destructor activity. Individual Audio/Visual
checkbox rows and slider thumb paint have [separate rendered evidence](audio-visual-locations.md).

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
`compare.py record`, and `ui/cases/preferences-widget-tree.json`. The reference
command uses `-m ui.preferences_widget_tree_original` and a private new
`--artifacts` directory. The recorder requires two independent agreeing runs.
