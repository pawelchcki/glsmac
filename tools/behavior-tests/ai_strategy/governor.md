# Governor worker assignment and specialist selection

The 1,620 worker cases run the complete base-yield and worker-assignment pass (`ai.strategy_base_yield.v1`) for one current base. It scans the base radius, computes resource yields, assigns citizens to tiles or specialists, updates intermediate ecology tally and status flags, and writes the resulting intake. The 1,640 specialist cases separately run specialist selection (`ai.strategy_best_specialist.v1`) and record its selected slot.

## Worker assignment

Base 0 is at (12, 8) on a flat 24 × 16 staggered map. All tiles are visible. Only the center starts worked. The faction has one base, no vehicles, no installed facilities, no completed projects, and no active planetary governor. Standard synthetic base, bonus, forest, sea, monolith and borehole resource rows are fixed in the world fixture. Resource caps are lifted. The fixtures vary food consumption, support minerals and satellite income directly, without running earlier phases of upkeep. [World fixture](world.py)

| Input | Meaning |
| --- | --- |
| `faction`, `population` | Owner slot 1–7 and base population in citizens. |
| `mode` | `computer` uses computer ownership with neutral faction priorities. Explore, Discover, Build and Conquer use a human owner with the governor and citizen management enabled and the named priority set. `all` enables the four priorities together. |
| `background`, `tiles` | Uniform background and four overrides in east, south, west, north order at (14, 8), (12, 10), (10, 8), (12, 6). The center is a moist land base. The terrain names encode altitude, rainfall, rockiness and improvement bits. |
| `food_per_citizen`, `support` | Nutrients required per citizen and the support-mineral cost supplied to worker assignment. |
| `satellites` | Three faction asset counts in nutrient, mineral, energy order. Their effects are applied to the current base. |
| `project`, `doctors` | The current queue head is design 0 or a Secret Project (production item ID −71). Up to three existing specialists begin in slot 0 with +2 psych each. |

`worked_mask` is the final 21-bit selection. `worked_tiles` gives the selected absolute (x, y) coordinates in the base-radius index order, including the center. `specialist_count`, `specialist_slots` and `specialist_adjust` read the final base fields. `intake` is the resulting nutrient, mineral and energy intake per turn. `eco_damage` is the intermediate terraforming value in the base's ecology field immediately after this call. `state_flags` is the base's final raw status word. The contract ends before subsequent ecology, psych and production processing.

### Base-radius index order

The 21 tiles of a base radius are indexed `0..20` in fixed offset order `(dx, dy)` relative to the base center `(bx, by)`:

| Index | `(dx, dy)` | Abs at `(12, 8)` | Index | `(dx, dy)` | Abs at `(12, 8)` | Index | `(dx, dy)` | Abs at `(12, 8)` |
| ---: | --- | --- | ---: | --- | --- | ---: | --- | --- |
| 0 | `(0, 0)` | `(12, 8)` center | 7 | `(-1, -1)` | `(11, 7)` | 14 | `(+3, -1)` | `(15, 7)` |
| 1 | `(+1, -1)` | `(13, 7)` | 8 | `(0, -2)` | `(12, 6)` north | 15 | `(+3, +1)` | `(15, 9)` |
| 2 | `(+2, 0)` | `(14, 8)` east | 9 | `(+2, -2)` | `(14, 6)` | 16 | `(+1, +3)` | `(13, 11)` |
| 3 | `(+1, +1)` | `(13, 9)` | 10 | `(+2, +2)` | `(14, 10)` | 17 | `(-1, +3)` | `(11, 11)` |
| 4 | `(0, +2)` | `(12, 10)` south | 11 | `(-2, +2)` | `(10, 10)` | 18 | `(-3, +1)` | `(9, 9)` |
| 5 | `(-1, +1)` | `(11, 9)` | 12 | `(-2, -2)` | `(10, 6)` | 19 | `(-3, -1)` | `(9, 7)` |
| 6 | `(-2, 0)` | `(10, 8)` west | 13 | `(+1, -3)` | `(13, 5)` | 20 | `(-1, -3)` | `(11, 5)` |

All tie-breaking across surrounding tiles uses this index order `1..20`. On cylindrical (non-flat) maps, `x` wraps modulo map width before bounds checking; out-of-bounds tiles are unavailable.

### Initialization, satellites and existing citizens

All integer divisions below truncate toward zero (`trunc(a / b)`), and `clamp(x, 1, 99)` clamps `x` to `[1, 99]`.

1. **Unavailable tiles and status reset**: Determine blocked tiles in the 21-tile radius (out-of-bounds, unexplored, hostile-occupied, or worked by another base) and clear any blocked bits from the existing worked mask except center bit `0`. Clear `state_flags` bit `0x8000` (water-tile-worked flag) and reset `specialist_adjust` to `0`.
2. **Satellite income**: Initialize the running nutrient, mineral and energy intake totals from the faction's orbital satellite counts `s` (for nutrient, mineral, energy respectively):
   - If the base has an Aerospace Complex, or the faction owns the Space Elevator or Cloudbase Academy: `contribution = min(s, population)`.
   - Otherwise: `contribution = min(trunc((s + 1) / 2), population)` (halved rounding up for non-negative `s`, then capped at `population`).
3. **Automated management**: Worker/specialist management is active if the owner is a computer faction, or if the owner is human and both the base governor and citizen management are enabled.
4. **Non-psych specialist stripping**: When automated management is active, any existing specialist whose specialist row has `psych == 0` is counted into `specialist_adjust` and subtracted from `specialist_count` (and compacted out of the packed specialist-slot list before worker assignment). Existing specialists with `psych != 0` (such as the fixture's `doctors` in slot 0 with `+2` psych) remain intact and leave `specialist_adjust == 0`.
5. **Pre-worked tile pass**: Start with `remaining = population + 1` (center plus `population` citizens) and an empty `new_worked_mask = 0`. If `remaining >= popcount(existing_worked_mask)`, iterate `idx` from `0` to `20`: for tile `0` and any already-worked tile, mark bit `idx` in `new_worked_mask`, add its yields to running intake (latching `state_flags |= 0x8000` if it is a sea tile), and decrement `remaining` (stopping if `remaining == 0`).
   - If `remaining == specialist_count + specialist_adjust` immediately after this pass (for example when `doctors == population`), skip tile assignment and starvation swapping completely and jump straight to finalization.
   - Otherwise, if center bit `0` was not yet added (because `remaining < popcount(existing_worked_mask)`), add center tile `0` now, mark bit `0`, and decrement `remaining`.

### Governor priority weights

Worker assignment computes five signed integer weights `(explore_wt, discover_wt, build_wt, conquer_wt, aggression)`:

- **Human owner with governor active**:
  - `explore_wt = 1` if Explore priority is set, else `0` (note: `1`, whereas the other three priorities use `2`).
  - `discover_wt = 2` if Discover priority is set, else `0`.
  - `build_wt = 2` if Build priority is set, else `0`.
  - `conquer_wt = 2` if Conquer priority is set, else `0`.
  - `aggression = +2` if Conquer is set; else `0` if Explore or Build is set; else `-2` if Discover is set; else the faction's `AI_fight` value.
- **Human owner without governor active**: all five weights are `0`.
- **Computer owner**: `(AI_growth, AI_tech, AI_wealth, AI_power, AI_fight)` from the faction profile (all `0` in the neutral computer fixture).

For the six contract modes:

| `mode` | `explore_wt` | `discover_wt` | `build_wt` | `conquer_wt` | `aggression` |
| --- | ---: | ---: | ---: | ---: | ---: |
| `computer` | 0 | 0 | 0 | 0 | 0 |
| `explore` | 1 | 0 | 0 | 0 | 0 |
| `discover` | 0 | 2 | 0 | 0 | −2 |
| `build` | 0 | 0 | 2 | 0 | 0 |
| `conquer` | 0 | 0 | 0 | 2 | +2 |
| `all` | 1 | 2 | 2 | 2 | +2 |

### Tile scoring and greedy worker assignment

While assigning workers (`remaining > specialist_count + specialist_adjust`), each iteration evaluates all available, unworked, in-bounds surrounding tiles in radius index order `1..20`. Let `pop = population`, `fpc = food_per_citizen`, `req_food = pop * fpc`, `rem = remaining` (the full remaining counter, including reserved slots for existing doctors), and `(cur_nut, cur_min, cur_ene)` be the current running intake totals.

For each candidate tile with raw yields `(n_raw, m_raw, e_raw)`:

1. **Food-urgency boost (`food_bonus`)**:
   - If `cur_nut + trunc(rem / fpc) >= req_food`: `food_bonus = 0`.
   - Else if `cur_nut + rem >= req_food`: `food_bonus = 2`.
   - Else (`cur_nut + rem < req_food`): `food_bonus = 8`.
   - Adjusted nutrients: `n = n_raw + min(n_raw, food_bonus)` if `food_bonus != 0` and `n_raw >= 0`, else `n = n_raw`.
2. **Scaling and zero-yield penalties**:
   - Start with `n2 = 2 * n`, `m2 = 2 * m_raw`, `e2 = 2 * e_raw`.
   - **Zero-nutrient penalty**: If `cur_nut <= req_food + pop` and `n2 == 0`, halve both minerals and energy: `m2 = trunc(m2 / 2)`, `e2 = trunc(e2 / 2)`.
   - **Zero-mineral penalty**: If `m2 == 0` and `food_bonus == 0`, halve nutrients: `n2 = trunc(n2 / 2)`.
3. **Weighted resource score**:
   - **Nutrient term**:
     - `nut_denom = clamp(2 * (cur_nut - trunc(pop / 3) - req_food + rem) - 2, 1, 99)`
     - `score_n = trunc(((explore_wt + 4) * n2 * 256) / nut_denom)`
   - **Mineral term**:
     - `project_term = +2` if the queue head is a Secret Project (production item ID `< -70`), else `-discover_wt`
     - `min_weight = project_term + aggression + conquer_wt + build_wt + 6`
     - `min_denom = clamp(trunc((cur_min - support + 1) / 2), 1, 99)`
     - `score_m = trunc((min_weight * pop * m2 * 64) / min_denom)`
   - **Energy term**:
     - `ene_weight = build_wt + 2 * discover_wt + 1`
     - `ene_pop = clamp(pop - conquer_wt, 1, 99)`
     - `ene_denom = clamp(cur_ene, 1, 99)`
     - `score_e = trunc((ene_weight * ene_pop * e2 * 64) / ene_denom)`
   - **Total score**: `score = score_n + score_m + score_e`.

**Selection, sea vs. land, and tie-breaking**:

- There is no direct preference between sea and land tiles in tile scoring; a sea tile and a land tile with equal yields score identically.
- `best_score` initializes to `0` and updates only on strict `score > best_score`. Equal scores therefore keep the **lowest radius index** (`1..20`), and tiles with `score <= 0` (such as barren `0/0/0` tiles) are never selected.
- **Mid-loop specialist competition**: When automated management is active, `pop >= 5`, `turn > 100`, and either `cur_nut > req_food` or no scanned tile produced nutrients, each available non-obsolete specialist slot `s` is scored as:
  - `spec_denom = clamp(cur_ene + specialist_adjust, 1, 99)`
  - `spec_score = psych * 64 + trunc(((build_wt + 2) * pop * econ * 64) / spec_denom) + trunc(((discover_wt + 2) * pop * labs * 64) / spec_denom)`
  - A specialist beats tiles on strict `spec_score > best_score`; if chosen, its slot is written at index `specialist_adjust` and `specialist_adjust` is incremented without decrementing `remaining`. (This branch is inactive in the turn-0 governor fixtures.)
- **Exhaustion and conversion to specialists**: If no unworked tile scores strictly above `0` (and no mid-loop specialist won), worker assignment stops immediately and every citizen still counted in `remaining` beyond `specialist_count` becomes a specialist during finalization.
- Otherwise, the winning tile is added to `new_worked_mask`, its yields are added to running intake (latching `state_flags |= 0x8000` if it is a sea tile), and `remaining` is decremented.

### Starvation-swap pass and `state_flags` bit `0x8000`

After assigning a tile:

- If `remaining > specialist_count + specialist_adjust`, continue to the next greedy iteration.
- Once `remaining <= specialist_count + specialist_adjust`:
  - If `cur_nut >= req_food`, worker assignment finishes.
  - If `cur_nut < req_food` (starvation), perform **one** final swap-evaluation pass over all available in-bounds tiles `1..20` (both worked and unworked), using the exact same scoring formula above (with current `rem = remaining`):
    - Among unworked tiles, track `best_idx` maximizing `score` with strict `score > best_score` (starting at `best_score = 0`).
    - Among already-worked non-center tiles, track `worst_idx` minimizing `score` with strict `score < worst_score` (starting at `worst_score = 9999`, breaking ties toward the lowest radius index).
    - If `best_idx > 0`, `worst_idx > 0`, and **strictly** `best_score > worst_score`:
      1. Tentatively remove `worst_idx` (subtracting its yields) and add `best_idx` (adding its yields).
      2. **Acceptance check**: Keep the swap **only if** the resulting nutrient intake satisfies `cur_nut >= (pop + 1) * fpc` (one full citizen above the current population's food requirement).
      3. Otherwise, **revert** the swap (subtract `best_idx` and re-add `worst_idx`).
    - Exit the loop after this single pass regardless of whether the swap was skipped, kept, or reverted.

**Exact rule for `state_flags` bit `0x8000` (water-tile-worked flag)**:

- Bit `0x8000` is cleared at the start of worker assignment.
- Every time an in-bounds **sea tile** (altitude class `< 3`, i.e., ocean or shelf) has its yields added **or** subtracted — during pre-worked accumulation, center addition, greedy assignment, tentative starvation swap, or swap rollback — bit `0x8000` is latched on (`state_flags |= 0x8000`).
- Reverting a failed starvation swap does **not** clear bit `0x8000`. Consequently, if a starving base finishes greedy assignment working only land tiles, attempts a tentative swap onto a sea tile because `best_score > worst_score`, and then reverts the swap because new nutrients `< (pop + 1) * fpc`, bit `0x8000` stays set even though no sea tile appears in the final `worked_mask`.
- Bit `0x0100` of `state_flags` is cleared when final base fields are committed; no other `state_flags` bits are modified by this routine.

### Finalization and intermediate `eco_damage`

1. **Specialist fill**: For each index `i` from `specialist_count` up to `remaining - 1`, select a specialist slot using the specialist-selection rule below (with the base's `population`, faction tech mask, and specialist minimum-size threshold `5` in the fixture) and write it into 4-bit slot `i` (when `i < 16`). Then commit `worked_mask = new_worked_mask`, `specialist_count = remaining`, and copy running intake into `intake`.
2. **Intermediate `eco_damage`**: Sum per-tile terraforming contributions across all 21 in-bounds base-radius tiles `0..20`:
   - Start with the count of present improvements on the tile from the set: Road, Mag Tube, Mine, Solar Collector / Tidal Harness, Farm / Kelp Farm, Soil Enricher, Condenser, Echelon Mirror, and Thermal Borehole.
   - If the tile is worked (`worked_mask & (1 << idx)`), double that count.
   - Add heavy-terraforming offsets regardless of whether the tile is worked: `+8` Thermal Borehole, `+6` Echelon Mirror, `+4` Condenser, `−1` Forest.
   - Facility reductions (not present in the base fixture): set the tile contribution to `0` if the base has both Tree Farm and Hybrid Forest; otherwise halve it (`trunc(val / 2)`) if the base has exactly one of them.

### Illustrative cases

- With one citizen, two food required, zero support and zero satellites, Discover works the east solar square and yields `[3, 2, 4]`, while Conquer on the same board works the north forest and yields `[3, 3, 2]`.
- **`workers-computer-0-3-2`** (`arid` background, `computer`, pop 3, `food_per_citizen=2`, `satellites=[3, 0, 2]`, tiles `farm/mine/solar/forest`): Halved satellites give `[2, 0, 1]`, center brings intake to `[4, 1, 2]`. Step 1 (`food_bonus=2`) picks `farm` (`10240`); intake becomes `[7, 1, 2]`, clearing `food_bonus` to `0`. Steps 2 and 3 pick `forest` (`5824`) and `solar` (`2560`) ahead of `mine` (`4608`, then `2304`) because `cur_nut <= req_food + pop` (`7 <= 9` and `8 <= 9`) halves `mine`'s mineral term while it yields `0` nutrients.
- **`workers-build-5-4-4` vs. `workers-conquer-5-4-4`** (`shelf` background, pop 4, `food_per_citizen=3`, `project=True`, `satellites=[1, 0, 0]`, `support=2`, tiles `mine/solar/forest/farm`): Both work all four land tiles (`worked_mask=341`, `intake=[8, 8, 5]`) and enter the starvation-swap pass (`8 < 12`). Unworked `shelf` scores `4096`. Under `build` (`min_weight=10`, `min_denom=3`), worked `mine` (halved for 0 nutrients) scores `3413 < 4096`, triggering a tentative swap onto `shelf` that latches `state_flags = 0x8000` before reverting (`9 < 5 * 3 = 15`). Under `conquer` (`min_weight=12`, `min_denom=3`), `mine` scores `4096`, tying `shelf`; strict `best_score > worst_score` fails, no swap is attempted, and `state_flags` remains `0`.
- **`v2-ai-strategy-0971`** (`arid` background, `discover`, pop 5, `doctors=3`, `food_per_citizen=1`, `project=True`, `satellites=[1, 11, 5]`, `support=12`, tiles `ocean/moist/rocky/mine`): Satellite income is `[1, 5, 3]` (mineral satellites capped at pop 5), center gives `[3, 6, 4]`. Because `rem = 5` includes the 3 doctors, `3 + trunc(5 / 1) = 8 >= 5` keeps `food_bonus = 0`, halving `ocean`/`moist` nutrients. Meanwhile `project=True` sets `project_term = +2` (instead of `-2`), so `mine` and `rocky` win the 2 available worker slots; final intake `[3, 11, 4]` enters the swap pass where `ocean` (`1024`) fails to beat `rocky` (`1920`), leaving `state_flags = 0`.
- **`v2-ai-strategy-1046`** (`moist` background, `build`, pop 4, `doctors=1`, `food_per_citizen=3`, `satellites=[11, 2, 0]`, tiles `rocky/farm/sea_fungus/shelf`): Nutrient satellites cap at `4`, giving `[6, 2, 1]` after center. After picking `farm` (index 4), `moist` background tiles and `shelf` (index 8) tie at `4096`; radius-index tie-breaking chooses indices 1 and 3 (`moist`), never touching `shelf` (`state_flags = 0`).
- **`v2-ai-strategy-1067`** (`shelf` background, `explore`, pop 11, `doctors=2`, `food_per_citizen=4`, `satellites=[2, 0, 6]`, `support=1`, tiles `rocky/fungus/river/arid`): Assigns `river` (index 6, `5472`) first, then fills the remaining 8 worker slots with the lowest-index `shelf` tiles (`1, 3, 5, 7, 9, 10, 11, 12`), leaving `2` doctors, `worked_mask=7915`, `state_flags=0x8000`, and `eco_damage=0`.

The citizen-plus-center count balances in every recorded allocation. Existing doctors exercise the assignment path with psych specialists present. Riot diagnosis and the decision to request doctors require additional callers.

## Specialist selection

Each case supplies all seven candidate rows as `[prerequisite, economy, psych, labs]`. Bonuses use signed resource units. For prerequisite IDs 0–6, bit *i* of `known_mask` grants technology *i* to the owner. The two negative sentinel IDs are −1 for available and −2 for disabled. `minimum_size` is the population threshold in the synthetic rules. The only output is the zero-based specialist slot.

Selection initializes `best_slot = 0` and `best_value = -999`, then scans slots `0..6` in ascending order:

1. Skip slot `i` if its `prerequisite == -2`, or if `prerequisite >= 0` and the owner lacks that technology. (`prerequisite == -1` is always available.)
2. Score each available slot as `value = 3 * psych`, plus `economy + labs` if `population >= minimum_size`.
3. Update `best_slot = i` and `best_value = value` only on strict `value > best_value`. Ties keep the lower slot index, and if no slot is available, slot `0` is returned.

The pairwise matrix puts two candidates into every ordered pair of slots and varies ownership, ties, one-point differences and populations below, at and above the threshold. Another 128 cases populate all seven candidate rows and sweep the ownership masks. Slot 0 can denote a winning candidate or the value returned with every candidate unavailable. The raw returned ID is preserved. [Generator](../generate_ai_strategy_governor.py)
