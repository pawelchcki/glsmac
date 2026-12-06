# Classic stacks, unit availability and sensor coverage

The suite reuses all 3,656 public fixtures and their ordered inputs. Every case restores a fresh Classic PE snapshot. The transfer, design and Former operations call complete original helpers. Sensor-source cases stop at the two outcomes of the Classic tile test. [Cases](../cases/classic-smac-pe-stacks.json) · [Classic recording](../observations/smac-gog-classic-pe-stacks.json) · [SMAX contract](../planet_events/stacks.md)

| Operation | Cases | Classic observations |
| --- | ---: | --- |
| Transfer | 876 | Twelve stack queries before movement. Positions, reciprocal links, both tile heads, improvement masks, occupant bytes and lift bookkeeping before lift, after lift and after drop. |
| Sensor source | 711 | Direct sensor presence on the queried tile and the nearest-base distance cache at the tested branch. |
| Design | 793 | Availability for the requested faction and prototype slot. When a base is supplied, the original coastal neighbor index. |
| Former availability | 760 | Land and sea eligibility for 19 actions under the specified prerequisites, project ownership and scenario setting. |
| Former site | 516 | Raw local action choice and sensor-site predicate for faction 1 at (8, 4). |

The transfers use a 16 × 8 doubled-coordinate map, predefined synthetic designs and up to twelve live vehicles. A slot of −1 terminates a chain. A unit lifted from the middle or moved back onto its own tile has a complete state record at each step. All 876 transfers match the expansion, including filtered component sums and the native cargo grade at each owner and morale setting. Both sets of Former cases also agree. The site query stops before an order is issued. [Shared design fixtures](../planet_events/designs.md) · [Shared Former fixtures](../planet_events/placements.md)

Classic tests for a Sensor Array inline when evaluating a site. The adapter supplies the queried coordinates at that tile lookup, runs the original address calculation and conditional branch, and reads the distance cache initialized to −1. In SMAX, the corresponding site query calls a sensor-source helper that can search nearby bases and return 2 for a Geosynchronous Survey Pod. The matrix treats all 711 as a comparison across different observation boundaries. For example, both executables report no sensor on the bare tile at (0, 0) with an unsurveyed base there. Classic leaves the cache at −1 and SMAX stores 0. Changing a Survey Pod flag has no Classic facility counterpart.

The design contract supplies raw slot, weapon, armor and ability IDs. Classic accepts the synthetic design at slot 14 with expansion mode off in the peer fixture. SMAX rejects it. The comparison labels requests with an enabled expansion switch, an edition-specific stock definition or an expansion-only component. Numeric slots do not establish that the editions contain the same named design. [Fixture adapter](stacks_original.py) · [Design and Former adapter](stack_sites.py)
