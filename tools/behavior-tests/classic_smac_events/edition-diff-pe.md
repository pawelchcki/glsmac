# Planetary events and deep diplomacy across editions

All **26,791 fixtures** in the ten Alien Crossfire archives have independently recorded Classic outputs. The two executables produced identical output objects for **25,092** and differed on **1,699**. Another Classic fixture verifies the Ascent to Transcendence using Classic's own production ID. [Reference catalog](reference-catalog.json) · [Executable comparison](edition_matrix.py) · [Offline tests](../test_classic_smac_pe_diff_original.py)

| Classic suite | SMAX archive | Shared equal | Shared different | Projection equal | Projection different | SMAX only | Classic only |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ecology | planet-events-native | 1,408 | 0 | 310 | 2 | 0 | 0 |
| ecology | planet-events-climate | 2,677 | 15 | 379 | 73 | 0 | 0 |
| pods-rules | planet-events-pods | 1,822 | 0 | 982 | 150 | 0 | 0 |
| pods-rules | planet-events-rules | 4,226 | 0 | 182 | 385 | 0 | 0 |
| pods-rules | Classic control | 0 | 0 | 0 | 0 | 0 | 1 |
| stacks | planet-events-stacks | 2,204 | 0 | 823 | 629 | 0 | 0 |
| diplomacy | diplomacy-deep-treaty | 2,326 | 0 | 260 | 40 | 0 | 0 |
| diplomacy | diplomacy-deep-trade | 2,252 | 0 | 0 | 0 | 0 | 0 |
| diplomacy | diplomacy-deep-probe | 726 | 0 | 292 | 391 | 0 | 0 |
| diplomacy | diplomacy-deep-acquisition | 1,311 | 0 | 90 | 12 | 0 | 0 |
| diplomacy-council | diplomacy-deep-council | 2,800 | 0 | 22 | 2 | 0 | 0 |
| **Total** |  | 21,752 | 15 | 3,340 | 1,684 | 0 | 1 |

**Shared** counts fixtures with comparable controls and observation boundaries. **Projection** counts paired fixtures where a stock ID, facility, faction, rules switch or checkpoint differs in meaning or availability. Each of the 5,024 projections still has the same case ID, algorithm and typed public inputs on both sides. The classification comes from those inputs and the contracts. Both columns compare the entire recorded output, including side effects such as a changed distance cache or a consumed random draw.

## Where the editions differ

- **Native capture and ecology.** Fifteen comparable residual-spawn fixtures differ in whether the executable consumes a random draw with expansion mode off. In `spawn-d0-e0-n0-r2`, SMAX consumes the draw and Classic proceeds without it. Another 73 expansion-enabled spawn fixtures differ. The two native-capture differences involve synthetic prototype slot 19. [Ecology and capture](ecology.md)
- **Pods, artifacts and victory.** The 535 differences involve artifact linkage, technology selection, weapon availability, Progenitor voting or raw production IDs. For the Ascent, Classic and SMAX both report faction 7 alone when its base produces the appropriate project. The Classic control `classic-transcending-active-7-item71` uses +71 where SMAX fixture `transcending-active-7-item102` uses +102. Classic reports no transcending faction on the original +102 fixture. The additional control appears in its own row. [Pods and rules](pods-rules.md)
- **Stacks and tile interactions.** Every transfer and Former decision agrees. The 629 differences consist of 608 sensor-source/cache comparisons and 21 design-availability decisions. The sensor comparison pairs Classic's inline tile test with SMAX's helper, which also searches nearby bases. [Stacks, designs and sensors](stacks.md)
- **Treaties, trade and probe missions.** All 2,252 negotiated trade results agree, including complete loan ledgers, energy transfers and per-faction map memory. The 443 diplomacy differences comprise 40 contact decisions, 343 field probes, 48 base probe menus and 12 faction technology setups. [Deep diplomacy](diplomacy.md)
- **Council.** All offered proposal lists, seven-faction ballot records and vote-purchase decisions agree. Only two requests to become Supreme Leader reach a different selection result. The supplied SMAX roster includes an alien faction that can object. [Council](diplomacy-council.md)

## Reproduce the comparison

The matrix validates the digest of each executable, the repeat count, the suite fingerprint and every case fingerprint. It joins on case ID, versioned algorithm and canonical typed inputs. A changed input under an existing ID is an error. Ordered lists, absent keys and JSON value types participate in equality. For a differing row the JSON lines give its source archive, case ID, projection reasons and every changed field. In the diff objects, `expected` is the recorded Classic value and `actual` is the recorded SMAX value.

```sh
export PYTHONPATH=tools/behavior-tests
python3 -m classic_smac_events.edition_matrix
python3 -m classic_smac_events.edition_matrix --suite ecology --rows different
python3 -m classic_smac_events.edition_matrix --rows 'Classic only'
```
