# Original Design Workshop native widget tree

The original starts the seeded Gaian/Citizen [opening fixture](../state_trace/ai-opening-contract.md).
The trace observes the initial map, opens Design Workshop with `u`, closes it
with Escape, and repeats both actions. The recorder verifies modal state,
rendered screen identity, and unchanged all-player world and prototype data
at the five settled checkpoints.

The [native Win reader](native_widget_tree.py) follows the verified Workshop
root's child array and checks each stored parent link. The root and its nine
registered children retain their rectangles through both opening and closing
cycles. All nine children have the native FlatButton class. Seven have known
action roles validated against visible labels and painted bounds in both open
frames. Two have zero-based ordinal identities and stay locally hidden
throughout this fixture. Their functions remain unclassified.

Within the observed subtree, `parent` identifies the normalized parent and
`registry_index` is the parent's zero-based native child-array slot. The
trace records native registry order. Painter order and z-order remain
unresolved. The visibility fields capture the local bit and the bit combined
with all observed ancestors respectively. Eight entries are visible within
the subtree when open and zero when closed. The Workshop root remains
registered in all five snapshots.

`local_bounds` is a half-open `[left, top, right, bottom]` rectangle in pixels.
Children use the top-left corner of their parent. The root uses the top-left
corner of the 1024 × 768 viewport. `viewport_bounds` includes the parent
origin and uses the unscaled viewport pixel space with rightward x and
downward y. Independent screenshots measure and label the seven visible
buttons. `painted_button_bounds` records their measured rectangles, which
agree with their native viewport rectangles at both open checkpoints.

This case covers registered children of the main Workshop window in one
stock opening. Painted component cards, picker cells, the roster, presets,
inline text, clipping and intermediate activity remain outside the registry
claim. Separate [main Workshop geometry](design-workshop-geometry.md) and
[nested Workshop geometry](design-workshop-nested-locations.md) cases measure
some of those elements. Two hidden native entries have measured logical
bounds and no painted rectangle in this trace.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
`compare.py record`, and `ui/cases/design-workshop-widget-tree.json`. The
reference command uses `-m ui.workshop_widget_tree_original` and a private
new `--artifacts` directory. Two independent runs must agree.
