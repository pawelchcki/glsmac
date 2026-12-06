# Classic SMAC and Alien Crossfire edition comparison

The checked-in matrix pairs **15,279** Classic cases with repeat-2 SMAX observations on identical public inputs. **15,177 complete outputs match and 102 differ.** Every difference is a hurry quote on production ID −68. The complete comparison runs under system Python using the two editions' recorded evidence. [Comparison code](edition_matrix.py) · [Offline regression test](../test_classic_smac_edition_matrix_original.py)

| Contract | Equal | Different | Classic cases without a paired archive in this branch |
| --- | ---: | ---: | ---: |
| Core map, technology and costs | 7,618 | 0 | 0 |
| Combat strength, morale, psi and terrain | 2,199 | 0 | 0 |
| Stock social ratings and switching costs | 1,852 | 0 | 0 |
| Human hurry quotes and payment | 803 | 102 | 0 |
| Energy allocation and inefficiency | 1,625 | 0 | 0 |
| Base squares and shared land-worker yields | 1,080 | 0 | 0 |
| Additional land and sea worker yields | 0 | 0 | 743 |
| Former work estimates and contributions | 0 | 0 | 568 |
| **Total** | **15,177** | **102** | **1,311** |

## The −68 hurry cases

Production ID −68 names the Bulk Matter Transmitter project in Classic. The same signed ID names the Orbital Defense Pod facility in SMAX. The public fixtures supply the same price in rows, mineral stock, faction and other controls to both editions. In `pay.-68.10.full`, both start with 10 minerals and 100,000 credits. The following fields come from the original quote and payment checkpoints. [Classic record](../observations/smac-gog-classic-economy.json) · [SMAX record](../observations/smacx-gog-2.0-economy-hurry.json)

| Field | Classic | SMAX |
| --- | ---: | ---: |
| Target minerals | 80 | 80 |
| Full price in energy credits | 560 | 140 |
| Minerals after payment | 80 | 80 |
| Credits after payment | 99,440 | 99,860 |

Across the 102 differing cases, all 102 full prices, 18 resulting mineral stocks and 4 resulting treasuries differ. The comparison preserves the original item identifier. It establishes how the two editions handle that identifier with the declared inputs. A same-named project comparison would require edition-specific IDs. [Economy contract](economy-contract.md)

## Matching and provenance

The comparison validates suite and case fingerprints, requires repeat count 2 and checks the expected executable digest separately for each edition. It joins on the algorithm identifier and canonical, type-preserving JSON input. Case IDs locate witnesses in the original records. Repeated equivalent SMAX inputs must agree. Each Classic case contributes one count. The comparison checks the full typed output tree, including state changes, labels and ordered checkpoints.

A fresh `compare.py record --repeat 2` capture with the local SMAX executable reproduced all 15,279 paired archived outputs. For the 576 shared land-worker cases the current SMAX adapter's source fingerprint differs from the original archive; the executable and all observed outputs agree. A supplementary SMAX repeat-2 run on the 568 Classic Former inputs also matched every turn estimate and contribution. That run used the terrain adapter from commit `44583ef654fbc11a9a16077ec470551587017641` in a separate checkout. Its recording stayed outside this branch, so the table lists these cases in the final column. The 743 extended worker fixtures have Classic evidence only.

From the repository root, print per-algorithm totals or inspect the complete input, both outputs and field paths for every difference.

```sh
PYTHONPATH=tools/behavior-tests python3 -m classic_smac.edition_matrix
PYTHONPATH=tools/behavior-tests python3 -m classic_smac.edition_matrix --topic economy --differences
```
