# Original Pirates cargo release and Scout landing

The original Pirates release a declared boarded Scout at Safe Haven when the Transport Foil starts in port. Offshore, the Foil carries the Scout from (1, 75) to shelf tile (2, 74) before releasing it. The released Scout then takes its own original action and moves to land at (3, 73). The Foil stays at (2, 74) through MY2105. The earlier original [unboarded route](ai-pirate-transport-contract.md) starts the Foil on the same offshore tile and reaches Port Svensgaard by a different path.

Both cases use the frozen seven-faction coastal opening, stock Transport Foil build and declared 1-to-29 mineral input from the unboarded reference. Before the MY2104 turn, the fixture verifies the two stock Pirates actors. It sets Scout slot 7’s order to 1 and the first native order word to 8, the Foil’s native slot. The [original human cargo trace](cargo-sea-fall-contract.md) establishes that this word identifies the transport during boarded order 1. The Scout’s second order word starts at its existing value 72. At Safe Haven the Scout and Foil already share a tile. The offshore case uses the earlier declared Foil placement and colocates its Scout on the same shelf tile. The recorder verifies the new tile occupancy, the cleared port vehicle flag and the full tile and actor readback before the original game resumes.

At Safe Haven, the Foil’s first observed action enters with the Scout’s order 1 and returns with order 0. The link word stays 8 and neither actor moves. The Scout’s own action then changes order 0 to 2 with three movement thirds spent. Both units stay at (2, 76) through MY2105. The 13-event sequence contains no Foil coordinate write or Scout first-order-word write.

Offshore, the Foil’s first action sets its order words to (2, 74), writes its coordinates, and returns with both actors at that tile and the Scout under order 1 with link word 8. The Scout’s first word briefly reads -1 and then returns to 8 inside that action. The Foil’s second action clears Scout order 1 to 0 and leaves the link word at 8. Then the Scout’s own action writes its first order word to 2 and ends on the land tile with order 24 and three movement thirds spent. The Foil’s last action records order words (37, 75), order 24 and nine movement thirds spent, at (2, 74). The 35-event trace includes 16 Foil coordinate writes and four Scout first-order-word writes.

Each case captures all seven factions, nine actors, eight cities, research, treasuries and directed relationships through the settled MY2105 map. The named delivery tile has altitude band 2 and contour 50. The land tile has altitude band 3 and contour 66. The original map camera at (13, 53) and measured city, governor, year and Turn Complete glyphs stay visible. The cargo action is outside that viewport. The release is established by paired native actions, boarded order and link readbacks, and the Scout’s subsequent independent action. The traces do not capture an Unload control, ship animation, later delivery, or the AI’s internal route scoring.

Run twice per case using fresh isolated original worlds and the pinned Windows Python helper. Keep runtime artifacts in a private directory.

```sh
python tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-pirate-boarded.json \
  --command "python tools/behavior-tests/state_trace/ai_pirate_boarded_original.py --assets $SMAC_ORIGINAL_ASSETS --wine $SMAC_WINE --artifacts $SMAC_PRIVATE_ARTIFACTS" \
  --output tools/behavior-tests/state_trace/observations/smacx-gog-2.0-ai-pirate-boarded.json \
  --repeat 2 --jobs 1 --timeout 600
```
