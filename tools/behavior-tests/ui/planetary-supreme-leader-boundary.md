# Original Supreme Leader boundary with seven opposing votes

These original Alien Crossfire 2.0 cases replay the same map, seven factions, Mind/Machine Interface and Gaian contacts as the [observed 20–7 passage](planetary-supreme-leader-below-threshold.md). The only input change between the two cases is stopping the original Gaia’s Landing editor increments at 17 or 18. Every increment has native readback. In both cases the Scenario Editor is off at the Council and its used flag remains set.

| Human Yea | Rival Nay | Original outcome | After the result OK |
| --- | --- | --- | --- |
| 17 of 24 weighted votes | 7 | Native -1 and “Measure Fails (3/4 Needed)” | Map with the six-row Commlink open and Detail Map focused |
| 18 of 25 weighted votes | 7 | Native 1 and “Victory: Deirdre!!!” | Diplomatic Victory, Gaian chronicle, distant memorial |

Both ordinary original ballots preserve the rival weights [1,1,1,1,1,2] and the final native votes [-1,-2,-2,-2,-2,-2,-2]. The human Yea is a real control click. The observed values locate the change between 17 and 18 for this electorate. They leave the underlying threshold arithmetic and other electorates unverified.

The records include 15 and 17 checkpoints. They compare all seven players’ native actor, research, treasury and relationship state and measure the original editor population badge, agenda, ballot controls, seven seats, tally and ending. The failed route retains its native tally after return and paints VOTES: 17 on the restored Commlink. The successful route retains its native tally through the memorial. Coordinates are half-open 1024×768 viewport pixels.

## Repeat the original capture

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture) and `compare.py record` with `ui/cases/planetary-supreme-leader-boundary.json`. The reference command uses `-m ui.planetary_supreme_leader_boundary_original` with a fresh private artifact directory. Two independent runs of both cases must agree.
