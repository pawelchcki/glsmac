# Classic SMAC and Alien Crossfire units and bases

The two executables agree on the complete output of **16,188 of 16,219 shared cases**. The **31 differing cases** measure movement or carrying capacity at two numeric design slots. All shared repair, monolith, fuel, transport-design, orbital drop, growth, upkeep, production, satellite intake, specialist, commerce and capture fixtures match. The join accounts for all 17,289 Classic cases and all 19,275 cases in the ten expansion archives. [Comparison code](edition_matrix.py) · [Offline regression tests](../test_classic_smac_ub_diff_original.py)

| Suite | Contract | Exact | Different | Classic only | SMAX only |
| --- | --- | ---: | ---: | ---: | ---: |
| units | `unit.mobility_capacity_range.v1` | 4,253 | 31 | 0 | 214 |
| units | `units_facilities.repair.v1` | 887 | 0 | 0 | 192 |
| facilities | `base.facility_upkeep.v1` | 1,081 | 0 | 6 | 266 |
| facilities | `base.nutrient_growth_decision.v1` | 1,471 | 0 | 0 | 0 |
| facilities | `unit.base_production_quote.v1` | 938 | 0 | 56 | 166 |
| orbital | `base_lifecycle.orbital_output.v1` | 1,004 | 0 | 0 | 672 |
| orbital | `base_lifecycle.specialists.v1` | 2,036 | 0 | 0 | 0 |
| lifecycle | `base_lifecycle.capture.v1` | 405 | 0 | 1,008 | 1,256 |
| lifecycle | `base_lifecycle.growth_and_upkeep.v1` | 3,030 | 0 | 0 | 200 |
| lifecycle | `base_lifecycle.ranked_commerce.v1` | 1,083 | 0 | 0 | 90 |
| **Total** | | 16,188 | 31 | 1,070 | 3,056 |

## The 31 differing fixtures

| Case family | Count | Observed values |
| --- | ---: | --- |
| Speed at design slot 19 | 12 | SMAX returns zero for the prototype, vehicle and vehicle with elite movement disabled. Classic returns positive allowances. At road rate three, positive offense and morale six the three Classic results are 15, 18 and 15 movement subunits. |
| Vehicle capacity at design slot 15 | 19 | All 19 cases have positive weapon offense. At stored capacity four and morale six, Classic reports four and SMAX seven. At stored capacity 255 and morale zero, Classic reports 255 and SMAX one. |

The slots and unit components are explicit inputs to both executables. These witnesses describe synthetic designs at those slots. The unit contract identifies the tested chassis, abilities and owners. Running the following command prints the two complete outputs, both case IDs and every differing field for all 31 witnesses. [Unit contract](units.md)

```sh
PYTHONPATH=tools/behavior-tests python3 -m classic_smac_units_base.edition_matrix --rows different
```

## How to read the counts

The comparison validates suite and case fingerprints, the executable digest and the two-run requirement for each recording. It joins on the versioned algorithm and canonical typed input, including list order. It retains all peer IDs when an input repeats and rejects conflicting outputs for duplicate keys. Exact equality includes ordered state transitions, decision checkpoints, all actor and base fields and every observed array element. Each shared row counts once on the Classic side. Use `--rows classic_only` or `--rows smax_only` for the individual unpaired witnesses.

- **Units** has 406 expansion-only profiles that request Battle Ogres, Brood Pit, Cloudbase Academy or Fuel Nanocells. [Unit exclusions](units.md)
- **Facilities** has 432 expansion-only inputs with incompatible facility IDs, projects, faction bonuses or Brood Pit. The 62 Classic-only cases exercise six starting-facility controls and 56 production variants without Brood Pit. [Facilities contract](facilities.md)
- **Orbital** has 672 expansion-only inputs that need a built Cloudbase Academy. The full 2,036-case specialist archive pairs. [Orbital and specialist contract](orbital.md)
- **Lifecycle** has 72 alien-faction and 18 Planetary Energy Grid commerce cases, 200 Energy Grid stockpile cases and 1,256 capture fixtures with expansion-only facilities. Of those capture fixtures, 248 also enable the faction technology-theft trait. Classic records 1,008 additional capture inputs using its ordinary facilities and its own spoils-of-war rule. [Lifecycle contract](lifecycle.md)

## Capture comparison with changed fixtures

Many of the Alien Crossfire plunder, deletion and technology-award inputs include facility 41. Classic uses that number for a different object. For a separate comparison, the Classic generator removes expansion-only ordinary facilities and clears the expansion faction trait. The comparison finds the corresponding recorded Classic input, removes facilities above 33 from the expansion **output** roster, then checks every other output field. Both raw records remain available. These pairs have different starting states and contribute zero cases to the shared-input totals above.

Of 1,256 expansion-only capture cases, 1,132 have equal projected outputs. In another 100, SMAX enters technology selection and Classic does not. In 76 of those 100, accumulated research also differs. For instance, `technology-1-0-0-01` requests a picker with captor 1, mode 0 and source 2. Its Classic counterpart `classic-technology-1-0-0-00` has the trait cleared and records no picker request. In the remaining 24 award cases, clearing the trait leaves no rule authorizing an award, so there is no corresponding Classic acquisition fixture. The command prints every source ID, corresponding Classic IDs, changed input fields and measured output differences.

```sh
PYTHONPATH=tools/behavior-tests python3 -m classic_smac_units_base.edition_matrix --capture-projection
```
