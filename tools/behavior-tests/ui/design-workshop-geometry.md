# Original Design Workshop client-pixel geometry

This case opens the Design Workshop, selects the stock Formers design, closes
and reopens the Workshop, then closes it again. It runs the original executable
with the seeded Gaian/Citizen [opening fixture](../state_trace/ai-opening-contract.md).
Every checkpoint verifies that the all-player world remains the same.

Each open checkpoint records the native logical Workshop window and six component
cards and seven rendered action buttons. The rectangle format is four integers
`[left, top, right, bottom]` with exclusive right and bottom edges. The axes point
right and down. `local_bounds` are in native pixels relative to the Workshop
surface. `client_bounds` translate the same rectangle by the native window
origin in the original 1024 × 768 game client. The private Xvfb display and game
client have the same pixel grid and origin. The existing fixture uses an actual
Windows 1024 × 768 client and verifies its origin when sending controls.

`painted_bounds` are extracted independently from screenshots. Button palette
components and rendered black text identify the seven actions. Their painted
bounds and translated native rectangles agree exactly. Continuous colored card
borders sit three pixels outside the corresponding native content bounds along
all four edges. The logical window can include transparent space. Its recorded
bounds describe the native surface placement. Closed checkpoints carry `null`
window geometry and an empty set of controls.

This case covers the thirteen named elements of the ordinary Workshop panel
at the tested viewport. Remaining geometry includes other resolutions, the
preset button strip, roster cells, component picker, modal dialogs, and overall
painted frame clipping. No screenshots or original artwork enter the evidence.

With the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
record using `compare.py record`, select `ui/cases/design-workshop-geometry.json`,
and use the reference module `-m ui.workshop_geometry_original`. Supply a new
private `--artifacts` directory outside the checkout. The recorder requires two
identical independent runs.
