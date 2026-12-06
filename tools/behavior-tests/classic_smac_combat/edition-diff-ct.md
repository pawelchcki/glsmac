# Classic SMAC and Alien Crossfire tactical combat

The five archives have **10,359 pairs with the same versioned contract and typed input**. Of these, **8,805 match on the complete output**. Every shared strength field agrees in another 1,060 cases. The remaining 494 pairs differ at the nerve-gas atrocity call or its follow-on diplomacy checkpoint. [Executable comparison](edition_matrix.py) · [Asset-free regression](../test_classic_smac_ct_diff_original.py)

| Suite | Exact | SMAX-only field | Dispatch signature | Dispatch and diplomacy fixture | Other differences | Classic only | SMAX only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| strength | 0 | 1,060 | 0 | 0 | 0 | 0 | 208 |
| defender | 1,345 | 0 | 0 | 0 | 0 | 0 | 0 |
| promotion | 1,929 | 0 | 0 | 0 | 0 | 0 | 48 |
| resolution | 4,375 | 0 | 480 | 14 | 0 | 0 | 0 |
| planetary | 1,156 | 0 | 0 | 0 | 0 | 144 | 2,304 |
| **Total** | 8,805 | 1,060 | 480 | 14 | 0 | 144 | 2,560 |

The join uses the versioned algorithm and canonical JSON input. Case IDs locate witnesses. The comparison validates the executable digest, repeat count, suite fingerprint and every case fingerprint in both archives. It compares all output types, keys, values and array positions, including ordered labels, visits, damage trajectories and final RNG state. Each Classic row contributes once. The SMAX-only column counts expansion rows without a peer under the same contract.

## Witnesses

| Coverage | What the archives establish |
| --- | --- |
| Strength | All 1,060 pairs agree on both strengths, effective morale, ordered modifiers and terrain label. SMAX adds `battle_state: [0, 0]` throughout. The 208 unpaired SMAX inputs comprise 144 Resonance component combinations and 64 ordered modifier cases with Resonance and Soporific Gas, 32 of which also use Dissociative Wave. In SMAX `psi-0596`, the Resonance modifier raises offense from 768 in shared control `psi-0549` to 960. The tactical strength grid contains no alien faction fixture. [Strength contract](strength.md) |
| Defender | All 1,345 selections and 2,856 ordered visits agree, including skipped candidates, strength pairs, scores and changes of leader on ties. [Defender contract](defender.md) |
| Promotion and withdrawal | All 1,929 outcomes agree, including 214 round trajectories and 119 stack permutations/selections. The 48 additional SMAX inputs use Dissociative Wave. It restores the withdrawal countdown from 0 to 5 for the lone speeder facing a Comm Jammer in `screen-1-1-1-open-0`. [Promotion contract](promotion.md) |
| Resolution | All nine stages are paired. In 480 applied-gas adjustments both editions produce the same strengths and labels. Classic dispatches three atrocity arguments and SMAX appends a fourth, zero. The same signature difference appears in 14 activated AI gas decisions, with both editions setting the same vehicle state and offense. [Resolution contract](resolution.md) |
| Planet Busters | All 144 orbital-only interceptions, 844 blast searches, 167 crater cases and one no-victim dispatch match completely. Of the 2,160 SMAX Flechette fixtures, 682 make an actual facility roll and 88 change the interception outcome relative to their no-site controls. An additional 144 targeted atrocity events have edition-specific contracts. [Planetary contract](planetary.md) |

**Nerve-gas diplomacy.** Ten of the 14 Classic consequence calls return normally and match SMAX on all nine common diplomacy fields. Four Classic terrestrial actors reach the sanction notice, in `gas_decision-3904`, `3908`, `3952` and `3956`. Each records one atrocity, a ten-turn notice and ten turns of sanctions conditional on dismissal. SMAX's alien-actor fixture records zero atrocities and sanctions. The two wanton-aggression cases also differ in blemishes and reputation. For all four the Classic record retains the pre-notice state. These nested fixtures differ in species and observation boundary, which limits attribution of the outcomes to an edition change alone.

**Planetary atrocity attribution.** The 144 Classic-only rows and 144 of the SMAX-only rows describe analogous targeted events. Each has the same typed public input, with a terrestrial actor in Classic and an alien actor in the SMAX diplomacy helper. All 144 dispatch pairs and all nine subsequent diplomacy fields agree. The separate comparison retains both contract names and both complete outputs. The other 2,160 SMAX-only planetary rows are the Flechette cases.

Run the comparison from the repository root with system Python. The JSON lines for differing rows include both raw outputs, all differing paths, case IDs and the fixture input. The `expected` side is Classic.

```sh
export PYTHONPATH=tools/behavior-tests
python3 -m classic_smac_combat.edition_matrix
python3 -m classic_smac_combat.edition_matrix --topic resolution --rows different
python3 -m classic_smac_combat.edition_matrix --planetary-atrocity
```
