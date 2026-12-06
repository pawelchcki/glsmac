# Classic SMAC and Alien Crossfire strategic AI

Of 12,682 paired fixtures, **12,486 have identical complete outputs**. Differences occur in 99 production retool classes, 36 facility maintenance quotes and 61 settlement scores. All four recommended social models and every candidate score agree in all 1,141 social cases. All 360 end-to-end unit production choices, 3,260 governor and specialist decisions, 1,376 terrestrial attack preferences, 1,514 former orders and 512 fleet upgrade outcomes agree, including the recorded side effects. Another 684 expansion fixtures require state that Classic cannot represent. [Classic catalog](reference-catalog.json) · [SMAX catalog](../ai_strategy/reference-catalog.json)

| Suite and algorithm | Exact | Different | Classic only | SMAX only |
| --- | ---: | ---: | ---: | ---: |
| social · `ai.social_policy_recommendation.v1` | 1,141 | 0 | 0 | 0 |
| production · `ai.production_claimed.v1` | 1,485 | 0 | 0 | 0 |
| production · `ai.production_facility_upkeep.v1` | 684 | 36 | 0 | 144 |
| production · `ai.production_retool_class.v1` | 429 | 99 | 0 | 528 |
| production · `ai.production_unit_choice.v1` | 360 | 0 | 0 | 0 |
| production · `ai.production_wants_prototype.v1` | 898 | 0 | 0 | 0 |
| governor · `ai.strategy_base_yield.v1` | 1,620 | 0 | 0 | 0 |
| governor · `ai.strategy_best_specialist.v1` | 1,640 | 0 | 0 | 0 |
| diplomacy · `ai_strategy.wants_to_attack.v1` | 1,376 | 0 | 0 | 12 |
| colony · `ai.strategy_colony_site.v1` | 827 | 61 | 0 | 0 |
| colony · `ai.strategy_former_order.v1` | 1,514 | 0 | 0 | 0 |
| colony · `ai_strategy.fleet_upgrade.v1` | 512 | 0 | 0 | 0 |
| **Total** | 12,486 | 196 | 0 | 684 |

Each row joins the versioned algorithm and typed JSON fixture, including array order. Each archive must validate against its suite and every individual case fingerprint, have repeat count two and identify the correct executable. The comparison visits every output field and distinguishes values, types, missing fields and sequence lengths. It preserves raw production IDs, as well as requested water mode on editions with different settlement interfaces. These two conventions matter when interpreting the totals. [Comparison code](edition_matrix.py) · [Asset-free regression tests](../test_classic_smac_ai_diff_original.py)

## What differs

| Observation | Classic | Alien Crossfire | Scope |
| --- | --- | --- | --- |
| Retool class at `retool-s2-i-70-q-64-built-none` | −39 | −70 | Project and orbital category boundaries and production item IDs differ by edition. Across identical raw item and queue numbers, 33 classes differ at strictness 1, 51 at 2 and 15 at 3. |
| Maintenance with a qualifying kind-12 faction bonus | Nominal fee of 1 or 7 energy credits | 0 credits | All 36 differing quotes have a matching conditional grant. Each nominal fee occurs in 18 differences. The other 684 comparable quotes agree. |
| Settlement value at `site-deposits-shelf-shelf-none` with water mode requested | 1 | 7 | Classic accepts a location. SMAX also accepts a water-mode argument. SMAX returns 1 for the location with water mode off. |

The default settlement comparison has **540 exact scores out of 540**. On the 348 worlds labeled for SMAX water mode, Classic executes its ordinary two-coordinate call. Its score happens to coincide with the SMAX water score in 287 worlds and differs in 61. The paired grid contains 336 toggle controls. All 336 have the same Classic score for both labels, while 57 change in SMAX. An additional repeat-2 SMAX control passed the default mode on all 348 water-labeled worlds and reproduced the Classic score in every case. The controls explain the interface difference and add no rows to the matrix. [Colony contract](colony.md)

The retool comparison measures **raw classification codes**. A repeat-2 Classic control reran the 54 differences where both input items have named counterparts. It used Classic slots 34, 38, 39 and 40 for SMAX slots 65, 69, 70 and 71, respectively. All 54 returned equivalent classes or item codes. The remaining 45 differences involve SMAX’s placeholder slot 64 or expansion-only Planetary Energy Grid (106). The 36 upkeep differences are prices measured in energy credits with identical ordered bonus rows and technology ownership. [Production contract](production.md)

## Expansion-only fixtures

The expansion archive includes 528 retool fixtures with facility bit 64 installed. This bit would extend beyond the Classic facility bitmap into a different base field. Another 144 maintenance quotes use facility slot 41, which lies in Classic's project range. The 12 remaining one-sided fixtures set at least one faction's alien flag. These three groups account for the entire difference between the 13,366 SMAX cases and the 12,682 Classic cases. [Production](production.md) · [Diplomacy](diplomacy.md)

## Inspect the evidence

Run from the checkout root. The JSON lines for differing pairs identify both archive IDs, the full public input, both outputs and every differing field. In the field differences, `expected` is Classic and `actual` is SMAX.

```sh
export PYTHONPATH=tools/behavior-tests
python3 -m classic_smac_ai.edition_matrix
python3 -m classic_smac_ai.edition_matrix --rows different
python3 -m classic_smac_ai.edition_matrix --topic production --rows smax_only
```
