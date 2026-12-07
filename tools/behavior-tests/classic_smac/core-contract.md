# Classic map distance, technology and costs

The Classic core recording covers 7,618 fixtures. Each output is a return value from a guarded call to the original helper. The generator selects comparable inputs from the published SMAX suites. All 7,618 complete outputs matched on fresh recordings from both executables. [Classic inputs](../cases/classic-smac-core.json) · [Classic recording](../observations/smac-gog-classic-core.json)

| Helper | Cases | Inputs and return units |
| --- | ---: | --- |
| Map-aware vector distance | 160 | Two parity-valid tiles on a staggered map, declared width and flat/wrapped flag. Returns the integer vector score. |
| Raw vector distance | 136 | Signed horizontal and vertical coordinate deltas. Returns the integer vector score. |
| Technology ownership | 216 | Faction slots 0–7, two prerequisite fields, technology ID, sentinel values and an owner bit mask. Returns a Boolean. |
| Technology category | 96 | Four signed category weights for one synthetic row, including tied weights. Returns the category index. |
| Technology prerequisite | 128 | Synthetic graph, ancestor and descendant IDs and a recursion-depth bound. Returns a Boolean. Omitted rows have disabled prerequisites and zero owners. |
| Human research cost | 340 | One human faction, invalidated cost cache, explicit saved technology count, ranking, rating, difficulty, turn, map scale, discovery and faction cost percentages, and stagnation switch. Returns required science points. |
| Human nutrient factor | 776 | Faction, GROWTH and nutrient rule factor across 764 standard-map fixtures and 12 custom-map fixtures. Returns the integer factor. |
| Human mineral factor | 4,667 | Faction, INDUSTRY and mineral rule factor across 4,655 standard-map fixtures and 12 custom-map fixtures. Returns the integer factor. |
| Prototype cost | 1,099 | Selected chassis, weapon, armor, reactor and synthetic component fields with an empty ability mask. Returns mineral rows. |

Both factor paths use a human faction and base ID −1. Standard maps carry an explicit size level. The custom cases use map-size kind 99. The generator uses the UI-calibrated v2 field names. Some inherited case IDs still contain older labels; the algorithm and input fields define the tested resource and rating. The reference uses the pinned executable's own mineral-factor switch table. [Factor contracts](../factors_v2.py)

Research cases supply the selected human's data in an eight-slot synthetic faction table with 8,380-byte records. Rival earned-technology and ranking fields and the selected faction's auxiliary adjustment start at zero. The observation covers the uncached query before ownership or progress changes. The prototype projection uses the 9 Classic chassis, 21 weapon and 10 armor slots as bounds. Component prices and ratings come from each case. The prototype helpers test the supplied numeric records across editions, independently of stock item names. [Research-cost scope](../research-cost-contract.md) · [Public SMAX helper contracts](../contracts.md)

These calls cover map scores, technology queries and prices. Pathfinding, stock research-tree progression, AI costs, build legality and production completion require separate observations.
