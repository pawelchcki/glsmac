# Base population and nutrient growth decisions

`base.nutrient_growth_decision.v1` has 1,471 synthetic cases for GOG Alien Crossfire 2.0. In each fresh Unicorn machine, `pop_goal_fac` and `pop_goal` return the required facility ID and the original population goal. Next, `base_nutrient` runs to return. Its revised stock, intake, consumption, surplus and growth rating carry into `base_growth`. The latter runs from its entry to the first observed decision checkpoint. The six checkpoint names in the record describe exactly when to sample a candidate.

| Growth checkpoint | Observation boundary | Recorded cases |
| --- | --- | ---: |
| `surplus_applied` | Immediately after adding the current surplus to nutrient stock | 521 |
| `normal_growth_before_recalculation` | After the population and stock writes and selection of the base for recalculation | 314 |
| `hab_limit_before_notice` | After writing reduced stock for a missing Hab Complex or Habitation Dome, before preparing its notification | 239 |
| `boom_before_recalculation` | After processing the boom population change and selecting the base for recalculation | 220 |
| `starvation_notice_dispatch` | At the first call to the starvation-notice routine, before its execution | 168 |
| `stagnation_return` | At the return instruction after storing the nutrient limit | 9 |

## Fixture and units

The active base is slot 1, owner 3, with another base of that owner in slot 0 and a foreign base of owner 6 in slot 2. Each project site independently takes one of four values: absent, local at the active base, elsewhere in the same faction or foreign. The two projects are Ascetic Virtues and Cloning Vats. Population is a signed byte in citizens. The faction population rule is a signed modifier. Facility bits independently specify the Children's Creche, Hab Complex and Habitation Dome. The fixtures include a Dome without a Complex and custom Hab thresholds. The returned facility IDs are 0 (none), 24 (Complex) and 25 (Dome). The population goal is the integer from `pop_goal`.

Nutrient stock, starting intake and the accounting outputs are measured in nutrient units. Each citizen requires two. The controlling human uses map size level 2 and nutrient cost rule 10. Base-specific cost and rating effects execute against the same base as cap and growth decisions. Fixtures vary faction GROWTH and the active Golden Age and drone riot flags; the ordinary profile clears both flags. Convoy inputs and the faction-total accumulation switch are zero. Stocks may start negative, and the recorded signed fields preserve this state.

The base is eligible for ordinary human notifications. A data guard allows writes to the declared stack, nutrient fields, population, effective GROWTH and recalculation base slot. The latter starts at −1. Original control flow selects the growth checkpoint. Execution ends there. Worker reassignment, post-growth yield recalculation, rendering, downstream starvation population loss, destruction, riot resolution and the final turn stock are outside this contract.

## Recorded witnesses

- A size-seven base with no habitats and neutral faction modifier reports facility 24 and a goal of seven. With 200 nutrients stored and no surplus, it holds 40 before its Hab notification. With Ascetic Virtues in the faction's other base it reports facility 0, a goal of nine, and reaches ordinary growth with population eight. The foreign project matches the absent project in this fixture.
- At size four, faction GROWTH +2, a Creche and two surplus nutrients, the Golden Age case reaches effective GROWTH +6 and the boom checkpoint. With one surplus it reaches the stock-addition checkpoint. The ordinary and riot cases at two surplus both record effective GROWTH +4. The same-faction Cloning Vats case booms at +4.
- Starting size four at 49 nutrients and a surplus of two produces 51 nutrients before further deficit processing. Starting at 50 instead reaches population five and stock zero before recalculation. Starting at zero with a deficit of one produces stock −1 in nutrient accounting and reaches starvation notice dispatch.
- The synthetic size-127, 2,000-nutrient full-box case with both habitats stores a population byte read as −128 on the ordinary growth path. With local Cloning Vats and the same surplus of two, it records 127 on the boom path. Both readings precede the worker recalculation.

The suite SHA-256 is `c05f91f54d53de6878efa1723748321f36c8e86fcdffb14bd653f49fd0e8b19a`. The canonical observation-array SHA-256 is `152fa237ab76dd7b319d6ad4d8c9927295d26e4e9bd8833d0b0c36f40240d150`. Both independent runs used Unicorn 2.1.4 and pefile 2024.8.26. [Generated cases](../cases/units-facilities-growth.json) · [Original observations](../observations/smacx-gog-2.0-units-facilities-growth.json)
