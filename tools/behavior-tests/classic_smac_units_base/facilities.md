# Population, nutrients, facility upkeep and production quotes

The Classic recording contains 3,552 fresh base fixtures. It preserves the same algorithm names, inputs and outputs as the three expansion contracts for every representable shared case. The generator also exercises 62 Classic-only controls. [Cases](../cases/classic-smac-ub-facilities.json) · [Recording](../observations/smac-gog-classic-ub-facilities.json)

| Operation | Classic cases | Paired with SMAX | Observed state |
| --- | ---: | ---: | --- |
| Population and nutrient growth | 1,471 | 1,471 | Required habitat, population goal, stock, intake, consumption, surplus, effective GROWTH and first growth decision |
| Maintenance | 709 | 703 | Individual quotes, treasury, accumulated maintenance, half-credit carry and remaining physical facilities at return or first refund |
| Construction eligibility | 378 | 378 | Prerequisite/eligibility checkpoint and final availability |
| Unit production | 994 | 938 | City production rows and the prototype surcharge flag |
| **Total** | **3,552** | **3,490** | **All 3,490 shared outputs match exactly** |

## Population and growth

A human faction owns base slots 0 and 1, and a rival owns slot 2. Slot 1 is active. The fixture varies physical Children’s Creche, Hab Complex and Habitation Dome installations, the faction population modifier, stock, intake, GROWTH, base mood, cap rules, and the host of Ascetic Virtues or Cloning Vats. Population is a signed byte in citizens. Resource quantities are signed nutrient units. Each citizen requires two nutrients, the nutrient cost rule is ten, and both convoys and faction upkeep accumulation are disabled. The two population helpers run to return, followed by nutrient accounting. The same machine then enters growth. Its first reached decision determines the sampled state. [Growth matrix](../units_facilities/growth-contract.md)

| Growth checkpoint | Cases | Sampling point |
| --- | ---: | --- |
| Surplus applied | 521 | After the surplus reaches storage |
| Ordinary growth | 314 | After population, storage and recalculation base writes |
| Habitat limit | 239 | After reduced storage, before the facility notification |
| Population boom | 220 | After the population and recalculation base writes |
| Starvation | 168 | At the first call requesting a starvation notice |
| Stagnation | 9 | At the return instruction after storing the limit |

At size seven with no habitats and 200 stored nutrients, a base without Ascetic Virtues retains 40 nutrients and requests facility 24. With the project in another friendly base the same fixture reaches population eight and selects slot 1 for recalculation. A size-127 citizen count at 2,000 stored nutrients reads as −128 after ordinary growth. Its local Cloning Vats counterpart stays at 127. The observations stop before worker reassignment, starvation loss or notification presentation.

## Maintenance and construction

Maintenance quotes each installed physical facility with its synthetic table cost, then runs the full base maintenance loop until return or the first treasury refund. The active faction starts with an accumulated maintenance total of seven. The Command Center controls reactor level and difficulty. Self-Aware Colony has a separate owner/rival host. The fixtures vary starting credits, INDUSTRY, half-credit carry, current production and table costs. Starting-facility bonuses have additional Classic-only tests because the corresponding SMAX grid installs an expansion-only faction rule in every fixture. Of 709 cases, 679 reached return and 30 reached a refund. Liquidation of an eleven-row Network Node returns 132 credits at INDUSTRY −2 and 77 at +3. [Maintenance matrix](../units_facilities/upkeep-contract.md)

Each eligibility query executes the complete Classic cdecl call with faction 2, base slot 0, the requested facility and the selected queue prefix. The 8×8 map controls water at the center and on neighboring squares. The original coastal helper reads its own neighbor table. Project controls assign separate own or rival hosts. The adapter samples the executed prerequisite boundary and checks the caller stack and boolean result at return. In 66 cases the prerequisite check rejected the request. The other 312 reached the base rules. A Command Center is unavailable with a friendly Command Nexus and available with a rival Command Nexus. Naval Yard construction is possible beside water and unavailable in a single-tile lake.

Ordinary facility IDs 1–33 have the same meanings in both editions. In Classic, IDs starting at 34 identify satellites, Stockpile Energy and then Secret Projects. Cases that name expansion ordinary facilities in those slots have no shared Classic fixture. Shared projects use the same zero-based project host offsets in both editions, with distinct facility-table IDs. The input field `expansion` records the SMAX runner’s mode for pairing. The Classic executable has a fixed edition. Only non-alien factions and common facility and project identities enter the eligibility matrix.

## Unit production

The complete vehicle-cost helper receives the design slot, base slot and a four-byte surcharge output initialized to −1. The fixture supplies stored row cost, production plan, faction band, component costs, triad, reactor, difficulty, percentage rule, completed-prototype flag, free-prototypes rule and the physical Skunkworks bit as applicable. A land design at difficulty two quotes 14 rows with its surcharge set, or nine with a Skunkworks and the surcharge clear. Costs are production rows before conversion to minerals. The 56 Classic-only faction-slot rows retain the faction, plan, cost and component controls from the expansion archive with Brood Pit cleared. [Production matrix](../units_facilities/production-contract.md)

Across the three expansion archives, 432 cases have edition-specific fixtures. They consist of 198 upkeep/availability cases requiring expansion facility IDs, 36 further availability cases requiring expansion project hosts, 32 maintenance cases requiring an expansion faction bonus, and 166 production cases requiring a Brood Pit. These counts assign each case to its first exclusion, so a case with multiple expansion requirements counts once. The full edition matrix enumerates input coverage. [Edition matrix](edition-diff-ub.md)
