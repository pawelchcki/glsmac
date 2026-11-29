# Original Global Trade Pact ballot and refusal

The original Alien Crossfire 2.0 starts in MY2101 with the stock seven factions, seed-1 map and the reciprocal Gaian contacts from the [Council agenda case](planetary-council-locations.md). The copied original Gaian faction data adds Planetary Economics through the [verified original source fixture](energy-market.md). The native ownership readback is [6,61]. The fixture uses the original opening treasuries and populations.

The Protocol Director paints Elect Planetary Governor and Global Trade Pact. Down selects the second row, whose painted bounds are [183,442,838,462]. The measured OK opens the original ballot. The board names the motion and describes its proposed effect as Commerce Rates Doubled. It shows five rival Nay markers and Morgan’s Abstain. The native faction votes start at [0,-2,-2,-3,-2,-2,-2]. The seven native weight fields are [1,1,1,1,1,1,2]. The board displays no per-seat weights. Opposing weights sum to six because Lal has weight two, while the displayed tally counts five Nay factions.

Clicking the real Yea changes the human vote to -1 and the displayed vote to Yea 1 / Nay 5. The original paints “Measure Fails” and sets native outcome -1 on proposal 3. The measured result OK closes the Council, opens the original six-row Commlink and restores Detail Map focus. The failed tally remains readable. The route compares all seven faction, actor, research, resource and directed diplomatic snapshots to the independently verified Council opening. The original initializes the rival contacts at the ballot as in that prior route. The tile visibility census and digest of the remaining observed tile fields agree across the seven checkpoints.

The trace measures agenda rows and focus, each faction’s picture, emblem, title, name and vote marker, the lower vote controls and tally glyphs, the result acknowledgment, and the returned Commlink. Rectangles are half-open viewport pixels in 1024×768. Coordinates and native registry visibility accompany the rendered observations. This case observes a failed Global Trade Pact and leaves passage, commerce effects, other electorates and later turns open.

## Repeat the original capture

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture) and `compare.py record` with `ui/cases/planetary-global-trade-vote.json`. The reference command uses `-m ui.planetary_global_trade_vote_original` with a fresh private artifact directory. Two independent runs must agree.
