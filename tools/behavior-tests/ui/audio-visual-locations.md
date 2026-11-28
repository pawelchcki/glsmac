# Original Audio/Visual Preferences locations

The original starts the seeded Gaian/Citizen [opening fixture](../state_trace/ai-opening-contract.md).
Ctrl+I opens Audio/Visual Preferences. The trace selects Whole Unit Blinks by
its measured visible checkbox, clicks the observed Cancel button, reopens
Audio/Visual Preferences, and closes it with Escape. Every checkpoint guards the
all-player game world. Reopening records the checkbox state after cancellation.

The coordinate space is the unscaled 1024 × 768 game viewport. The top-left
origin has x pointing right and y pointing down. Rectangles use `[left, top,
right, bottom]` with exclusive right and bottom edges. The native window and
checkbox-list rectangles describe their logical bounds. Six tab buttons, Gamma
Correction, Restore Defaults, OK, Cancel, and the four volume toggles have both
logical and painted bounds. The Main toggle keeps its logical bounds while its
colored top edge recedes by one row at the pending-checkbox checkpoint. Native
tab selection is checked against the painted highlight. Each volume slider records native bounds, thumb placement, range,
and value. Its visible thumb paint has a one-pixel inset on each edge in the
open and reopen frames. The Main thumb loses two additional painted top rows at
the pending-checkbox checkpoint. Each of
the eight checkbox rows includes label ink, observed checkbox paint, and checked
state from the rendered checkmark. Closed checkpoints contain no panel.

The observed window border includes ornamental and obscured edges. Only the
native logical window bounds are declared. Additional work remains for scrollbar
arrow and track paint, precise checkbox hit targets, focus, audio effects,
alternate view sizes, and the contents of other preference tabs.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
`compare.py record`, and `ui/cases/audio-visual-locations.json`. The reference
command uses `-m ui.audio_visual_locations_original` and a private new
`--artifacts` directory. Two identical independent runs are required.
