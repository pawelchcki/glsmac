# Technology, energy and map negotiations

`diplomacy.negotiated_trade.v1` has 2,252 independent GOG Alien Crossfire 2.0 cases. All monetary values are integer energy credits. Valuation scores, faction rankings, map masks and dialog selections retain their own units. Each case restores the original PE data and register state before setting its synthetic fixture.

| Mode | Cases | Entry and observations |
| --- | ---: | --- |
| Technology exchange | 426 | `tech_analysis` at `0x53E800` runs through the table and fills two offered and four wanted slots. Each output pair is a technology ID and its score. An empty slot has ID −1. |
| First exchange refusal | 192 | The `tech_trade` block starting at `0x541184`, after caption preparation, reads the current parties' relationship and negotiation state. The original destination identifies either the hostility refusal branch or continuation to the next negotiation test. |
| Technology purchase | 576 | `buy_tech` at `0x5401A0` runs to return with an ordinary technology proposal (4). The cases capture the posted quote, insufficient-funds variant, silent refusal, both treasuries, and RNG state. The player declines every offered purchase. |
| Loans and energy gifts | 638 | `energy_trade` at `0x540630` runs with no exchangeable technologies. Cases capture loan terms, the player's decision, changes to both treasuries and both directions of the loan ledger, and the provider's patience. A separate call to `energy_value` at `0x53A1C0` measures the diplomacy value score of the provider's starting treasury. |
| Map offers | 420 | `propose_trade_maps` at `0x545D60` runs to return, including `trade_maps` on acceptance. Cases capture the dialog, map-trade flag, both faction trade-history masks, rival patience, each tile's visibility mask and all seven playable factions' remembered item masks. |

## Fixture and output

The two-element input fields list the player followed by the rival. Relationship flags, loans and payments are directed toward the other party. In the energy and map records, patience is the rival's directed signed-byte field. Purchase records cover the friendship, research-data and energy-payment counterproposals. Energy records cover friendship, research-data and scheduled loan payments. Faction file identifiers are synthetic fixtures for the University's purchase policy and Morgan's lending policy. The fixture fixes the world to single player, with zero bases, zero vehicles, neutral AI priorities and a separately seeded diplomacy RNG.

The exchange table supports up to eight synthetic rows in the original 89-slot table. Rows specify their ID, a bit mask of owners, and four category weights in game-table order. Supplied rows have no prerequisites. The generator crosses ownership, weighting, the scenario's no-tech-trading rule, and shared versus exclusive ownership. Purchase fixtures supply an already-selected offer, two rankings for each party, the current turn, a quoted-price surcharge flag, the rival's hostility classification and the buyer's available credits. The ordinary purchase call still executes the original technology valuation, price calculation, threshold comparison, string formatting and RNG. Generated map cases use five tiles with distinct initial visibility patterns and synthetic improvements. No settlement-discovery work occurs in this map fixture.

The two presentation callbacks observe the dialog key and its first three numeric substitution slots, or the console refresh argument. Numeric slots begin at −1 so a dialog that leaves them untouched can be distinguished from a posted zero. The modal callback returns the supplied player choice for energy negotiations and zero for other modes. The renderer returns from its refresh request without a window. The order of these events is part of the evidence. The first exchange refusal mode stops at either `0x542097` (refusal) or `0x541218` (continue). Its outcomes establish only that decision. The remaining exchange workflow, accepted technology purchases, subsequent research acquisition, loan collection on later turns, world-map base visibility, and rendered or localized dialogs are outside this contract.

## Recorded witnesses

- With 99 credits, the ordinary purchase returned silently for a 100-credit technology. The energy-payment counterproposal produced `BUYTECHHIGH0` with that price. At 100 credits the ordinary proposal produced `BUYTECH0`.
- At turn 400, a fixture with one owner, a high price and hostile classification posted 2,125 credits. Adding a pact posted 550. With five owners and that pact the quote was 150.
- A lender with 505 credits offered 168 credits. The `ENERGYLOAN2` dialog parameters specify payments of 3 credits per year for 100 years. Accepting transferred 168 credits and set the borrower’s balance to 300 and its payment to 3. Declining left both ledgers unchanged.
- In the paired gift cases, a provider with 50 credits offered a loan. Raising its treasury to 51 triggered an immediate gift of all 51 credits and raised its patience from 1 to 3. The console refresh preceded `ENERGYFREEBIE0`. That dialog left the numeric slots untouched.
- At friction 4 a pact partner agreed to the map exchange, added two points of patience, and updated the synthetic tiles. At friction 5 the same pair received `REJMAPS` and retained their prior map data.

See the [case matrix](../cases/diplomacy-deep-trade.json) and the [repeat-two observations](../observations/smacx-gog-2.0-diplomacy-deep-trade.json).
