# Calendar, game rules and victory decisions

The 4,793 cases in `planet_events.game_rules.v1` use the GOG SMAX 2.0 executable. The recorder ran each fixture twice. Faction arrays in inputs and outputs use playable slots 1 through 7 in order. A faction mask uses bit `1 << slot`. [Cases](../cases/planet-events-rules.json) · [Observations](../observations/smacx-gog-2.0-planet-events-rules.json)

| Operation | Cases | Original observation |
| --- | ---: | --- |
| `calendar` | 240 | Scenario reset fields, start year, normal retirement year and mission year |
| `rating` | 960 | Integer rating for supplied points, faction difficulty and rules |
| `score` | 528 | Native-life adjustment, nine score components, total, stored faction score and resulting rating |
| `market` | 1,133 | Complete energy quote from the multi-base `corner_market` call |
| `ballot` | 622 | Completed Supreme Leader ballots, counted vote weights and resolution |
| `victory` | 428 | Retirement and economic victory checks through the first end-of-game faction scan |
| `transcending` | 441 | Global and per-faction predicates on synthetic project sites and signed production IDs |
| `event_clock` and `event_draw` | 441 | Changes to event timers, perihelion transitions, base and event index draws |

## Calendar and rating

`clear_scenario` initializes six consecutive scenario fields from deliberately nonzero starting contents. Inputs supply global difficulty 0–5, a starting mission year and the two normal retirement year settings. The adapter passes the measured start year to a separate, complete `game_year(turn)` call. Turns include −1 for a pre-start query and the offsets immediately before, at and after the two ordinary retirement dates. In the 2100-start fixture, difficulty 2 chose retirement in 2500 and difficulty 3 chose 2400. Both returned 2100 for turn zero.

`get_rating` receives the faction slot and raw score points. The adapter varies the queried faction's difficulty and all 32 combinations of intense rivalry, blind research, iron man, tech stagnation and spoils of war. At difficulty 5 with 1,337 points, intense rivalry changes the returned rating from 125 to 133. The other four switches preserve the rating for identical points and difficulty throughout the matrix. This observation covers the conversion of supplied points to a rating. Earlier point accumulation, research speed, technology awards and saved-game enforcement have separate behavior.

The `score` operation starts within `compute_score` once the nine score component values are available. The first component holds the supplied points and the other eight start at zero. The normal single-faction scoring path sums them, applies the native-life world setting, and stores the faction score. The adapter measures the resulting components, total and stored score, then passes that stored score to the complete `get_rating` helper. The matrix crosses all five rule switches with scenario and scenario-cheated flags, sparse/average/abundant native life, and integer rounding boundaries. With average native life and 1,337 points, Iron Man left the total at 1,337 and wrote a faction score of 2,674. Marking the scenario as cheated restored the stored score to 1,337. With abundant native life and Iron Man, the ordinary world produced a 334-point abundance component, total 1,671 and stored score 3,342. The scenario flag bypassed the abundance adjustment. Calculating the initial components from a live empire and comparing scenario objective scores between factions are outside this interval.

## Whole-market quote

The adapter calls `corner_market(buyer)` once per case. The executable scans the ordered base roster and calls the original per-base pricing routine when appropriate. The sole output is its integer return in energy credits. There is no host-side summation or minimum-price adjustment.

The map is 64 × 8 in doubled coordinates. Each of up to 24 bases has an owner, population and optional headquarters. For zero-based roster index `i`, the synthetic position is `x = 2 × ((11 × i) mod 32)`, `y = 2 × (i mod 4)`. Separate flat and wrapping worlds exercise headquarters distance. Each faction has a supplied treasury and a directed relation toward the buyer. Supported relations are neither flag, pact, surrender and both. The buyer is human. All slots have difficulty 3. Bases have their original owner, no garrison, no riots and no facilities beyond a possible headquarters. Prior corner-market costs, prior mind control and commerce modifiers are zero.

The empty roster returned 1,000 credits. A 24-site fixture returned 141,751. In one ten-base world, owner 7 having a pact alone or surrender alone produced a quote of 242,253 for buyer 1. Both flags together produced 16,950. This scope extends the separate [per-base pricing contract](../diplomacy_probe/pricing.md) to the original game's full valuation. Payment and passage of subsequent turns are outside the quote.

## Council resolution

The probe starts at entry to `CouncWin::make_resolution` with proposal 1, a named candidate, no governor, and a completed synthetic roster. Each slot supplies an explicit integer vote weight and a yes, no or absent ballot. Living and Progenitor masks are independent. The original totals the ballots and writes its resolution. The checkpoint precedes the session bookkeeping and notification code. We read the total, supporting and opposing weights from the original frame and the signed resolution from the Council object. Weights are inputs, independent of the existing [Council vote-allocation and eligibility contract](../diplomacy_probe/council-contract.md).

The boundary sweep covers total weights 1 through 80, including each remainder on division by four. A 2–2 tally rejected the proposal. A 3–1 tally passed. Both 3–2 and 4–2 passed. These cases distinguish the executable's integer threshold from a rule that always rounds three quarters upward. Zero counted weight rejected the proposal.

## Victory scan and transcendence predicates

The `victory` operation starts at `end_of_game(1)` with clear game-state and victory fields and stops just after its first faction scan. Turn and mission year are separate inputs. Each faction supplies its scheduled market turn and invested amount. The fixture varies the living mask, player, pacts directed toward the player, cooperative-victory rule and retirement year. The sudden-death objective is disabled. The faction roster has no Progenitors. The output preserves raw victory type, game-state flags and the seven faction flag words. In the recorded worlds the retirement boundary produced type 8. An economic win by the player, a cooperative pact partner and an opponent produced types 12, 13 and 14 respectively. Simultaneous deadlines exercise iteration order and the early stop for a player win. The later victory presentation and final scoring remain outside this checkpoint.

`transcending` calls both complete named helpers, `ascending()` and `transcending(slot)`. An input supplies the Voice of Planet project site (−1 for absent), each base owner and the raw signed production ID. With the Voice present and slot 7 holding production value +102, the per-faction return for slot 7 was 1. With −102, the return was 0. The sign is preserved in the fixtures. This pair measures what these helpers read from a synthetic production field. Acquiring the Voice, completing the Ascent and declaring a winner require other paths.

The event operations begin at the original global event entry. Their clock, RNG and dispatch boundaries are specified in the [random event contract](random-events.md).
