# Original Planetary Governor vote and result

The original replays the full-contact [Council agenda and ballot fixture](planetary-council-locations.md)
through its four independently recorded checkpoints. It clicks the measured
Vote button, presses Down from Abstain to Deirdre, and clicks the candidate
picker's measured OK. The final OK closes the result and returns to the map
with the six-row Commlink list still open. The trace measures that list and
its Council button as well as the lower HUD's Detail Map focus. No turn advances.

The Eligible Candidates picker paints Abstain and all seven leaders. The
selected highlight moves from row zero to row one while every measured row
and its label stay in place. The record includes all row and glyph rectangles,
OK and Cancel, and the caption, emblem, and message frames. The candidate
picker's locations and highlight come from rendered pixels. The separate
Council window remains registered during those checkpoints.

Before OK, the Council's native vote field for the Gaians is zero. The other
six faction vote fields each name their own faction slot. After OK the seven
vote fields are `[1, 2, 3, 4, 5, 6, 7]`, with weights `[1, 1, 1, 1, 1, 1, 2]`.
The original displays Lal Elected and the native Governor changes from `-1`
to faction slot `7`. The result has seven reflowed leader seats with Lal in the
center. The painted result OK matches its registered lower HUD widget. The
native tally, winner and outcome code remain after the result closes.

Each checkpoint verifies the all-player world, research, energy, units,
bases, and every directed relationship field against the pre-vote ballot.
Those fields stay fixed through the vote and return to map. The new trace
records the complete returned world and the digests of the complete snapshots
through the candidate picker and result. The original Council's governor,
proposal, pending and vote fields are also recorded independently of paint.

Rectangles use half-open `[left, top, right, bottom]` edges in the unscaled
1024 × 768 viewport, with a top-left origin. This case covers one early
Governor election and one human vote. Other candidates, abstention outcomes,
ties, other proposals, commerce effects, and later political changes remain
outside this trace. Raw screenshots and original art stay in private captures.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record` with `ui/cases/planetary-governor-vote.json`.
The reference command uses `-m ui.planetary_governor_vote_original` and a new
private `--artifacts` directory. Two independent runs must agree.
