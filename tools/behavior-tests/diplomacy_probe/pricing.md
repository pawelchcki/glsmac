# Base mind-control and corner-market prices

Each case calls the GOG SMAX 2.0 `mind_control` entry twice. The first call
requests the direct price to mind-control base 0 for faction 1. The second
requests that base's contribution to faction 1's corner-market valuation.
Each call starts a fresh single-player x86 fixture with the same inputs.
The two signed returns are recorded as `mind_control` and `corner_market` in
energy credits. A direct quote of −1 is preserved (the target is itself the
Headquarters). This contract ends when the helper returns, before any purchase,
payment, mission resolution, UI dialogue, or ownership transfer.

## World and inputs

The target faction is 2. Its base 0 occupies (0, 0) on a 64 by 32 map in
original doubled horizontal coordinates. `hq` is null for a faction without
a Headquarters, [0, 0] for the target base itself, or a valid in-bounds
coordinate of the same parity for the second base. The latter is owned by the
target and contains the Headquarters. `flat_map` selects the native map flag.
The actual helper searches the base roster and evaluates HQ distance.

| Input | Unit or encoding |
| --- | --- |
| population | Target citizens, 1–127 |
| facilities | Any distinct subset of genejack (Genejack Factory), creche (Children’s Creche), and punishment (Punishment Sphere) |
| stapled, former_buyer | One remaining turn of nerve stapling when true. The former owner is the buyer when former_buyer is true, otherwise the target |
| state | normal, riots, or golden_age |
| relations | Buyer’s flags toward target, none, treaty, pact, or pact_treaty |
| grievance | Target’s flags toward buyer, none, revenge, atrocity, or both |
| humans, target_difficulty | Human factions selected from buyer and target. Target difficulty is the native level 0–5 |
| target_credits, target_market_cost | Two independent faction energy fields, each 0–4095 credits |
| buyer_mind_control_total | Native history counter, 0–127 |
| buyer_commerce_bonus, target_commerce_bonus | Native commerce technology bonuses, each 0–4 |
| garrison | Ordered list of zero to four target units at the base. Each uses a synthetic basic prototype with plan offense, combat, or defense and a boolean Polymorphic Encryption ability |

The unit list initializes the tile occupancy, vehicle count, bidirectional stack
links and prototype records. Each unit has its own global basic prototype slot.
The executable performs vehicle lookup, stack traversal and ability queries.
The adapter supplies the two stack dispatch table entries from the verified
image. All fixture data is read-only. The original function uses its own stack
argument slots as scratch space.

## Evidence and bounds

The 1,245 unique inputs cover twelve HQ placements or absence, map wrap, facility
combinations and stapling. Other matrices cross directed relationship flags,
prior ownership, base state and commerce bonuses, human participation and
difficulty, history and treasury rounding boundaries, and ordered garrisons
with defense and offense plans and independently positioned encryption.

These quotes cover the selected base pricing helper. Cornering the entire
market, unit subversion prices, tech theft, mission eligibility, PROBE ratings,
Hunter-Seeker checks, random rolls and the subsequent faction or base changes
remain outside this contract.

[Generator](../generate_diplomacy_probe_pricing.py) · [Inputs](../cases/diplomacy-probe-pricing.json) · [Original observations](../observations/smacx-gog-2.0-diplomacy-probe-pricing.json)
