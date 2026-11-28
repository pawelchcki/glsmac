# Original Hive Commlink and treaty refusal locations

This case follows the existing [nine-checkpoint Hive refusal route](../state_trace/hive-commlink-negotiation.md)
through Commlink, Yang's greeting, the barter, the technology appeal, the
treaty, further business, and return to the map. It uses that case's two
verified starting contact writes. All actions and consequences then run through
the original UI. Each live checkpoint must match the independently recorded
all-player world, research, resources, and all relationship slots. The two
directed relationship words change only at the previously observed points.
The final relationship retains Truce without a Treaty of Friendship.

The native portrait popup is registered beneath the upper map window and
covers `[178, 105, 878, 555]` in the unscaled 1024 × 768 viewport. Its native
registry contains an acknowledgment button and, on prompted stages, a
composite list. At the treaty and further-business checkpoints it also contains
a hidden retained dialog. The observer records registry order and both local
and inherited visibility, preserving the retained dialog and its children.

Native coordinates and paint use half-open `[left, top, right, bottom]`
rectangles and a top-left origin. Dialog descendants use parent-relative
coordinates. The Commlink window is registered under the lower HUD but its
own rectangle is already viewport-relative in this original path. Its Council
child uses the Commlink window's origin. The Council face matches that translated
position, and Yang's row, Vote count, and the list's painted border are measured
from pixels. The Commlink button matches its native rectangle on the map and
while its list is open.

Each negotiation frame records the painted portrait frame, header, message
panel, upper border stroke, OK, and the five visible lower HUD buttons. OCR
checks each choice's observed role, and the record retains the row's painted
surface, label ink bounds and highlight. The original composite list exposes
its native count and selection, which agree with the independent highlight.
Down moves selection from acceptance to refusal while the separate global
focused-control pointer stays on Profile. The visible Truce label is measured
at further business. The trace retains semantic choice names and geometry.
The original portrait pixels, dialogue text and screenshots stay private.

The scope is one known-contact Hive refusal route. Portrait animation timing,
clipping, painter order, other leaders, accepted exchanges and Treaty acceptance
remain outside this recording.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record` with `ui/cases/hive-diplomacy-locations.json`.
The reference command uses `-m ui.hive_diplomacy_locations_original` and a
private `--artifacts` directory. Two independent runs must agree.
