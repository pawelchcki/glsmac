# Former action availability and tile evaluation

The `placement` operation contributes 1,276 cases to the stack and sensor suite. It calls complete original functions at their cdecl entries.

## Action availability by medium

The 760 `availability` cases call `terrain_avail` for both land and sea. They cover all 19 Former actions from farm (0) through level terrain (18), including road (5), magtube (6), bunker (7), airbase (8), sensor (9) and aquifer (15). The two land/sea prerequisite fields use −2 for a disabled rule, −1 for no prerequisite, or a synthetic technology ID. Technologies 0 and 1 have no prerequisites. The two-bit `known` mask gives their ownership to the querying faction. `project_owner` selects which faction owns the Weather Paradigm, or 0 for an absent project. `no_terraform` sets the scenario's no-terraforming flag.

The outputs are the original `land_available` and `sea_available` booleans. For instance, with tech 0 required on land, tech 1 at sea and only tech 0 known, the sensor action was available on land. With its prerequisites unknown, owning the Weather Paradigm made both raise actions available. Setting the scenario flag disabled both, while the aquifer remained available in the equivalent fixture. These calls operate on faction and rule data. They take no site coordinates.

## AI decisions at a site

The 516 `site` cases call `can_terraform(1, 8, 4, 0, -1)` and `good_sensor(1, 8, 4)` on the same flat 16 × 8 grid. The raw `former_choice_code` is the AI's local Former action selection, with no base context. `good_sensor` records the AI's assessment of that specific Sensor Array site. No order is issued. Actual movement, manual order validation, construction time and changes to tile improvements have separate contracts.

The center uses the supplied altitude band, rainfall, rockiness, item mask and territory owner. Every surrounding tile starts as unoccupied dry lowland of the requested owner. Territory is −1 for unclaimed or a playable faction slot. An optional faction-1 Sensor Array occupies (6, 4), (4, 4) or (0, 0). All 19 Former actions use tech 0 on both land and sea. The fungus improvement prerequisite also uses tech 0. The `knows_tech` switch assigns or withholds it. The fixture has no bases, vehicles, projects, random resource scattering, human factions or diplomatic agreements. Other fields start at the pinned PE's initial values.

The surface matrix includes deep water, shelf, shoreline and high terrain, along with river, road, magtube, bunker, airbase, sensor, fungus, farm, forest, mine, solar collector, condenser, borehole and monolith masks. On the dry faction-1 frontier the original accepted the bare site with no sensor, rejected it with an owned sensor at (6, 4) or (4, 4), and accepted it with an owned sensor at (0, 0). A bare deep-water site returned Former choice 0 or 20 as technology ownership changed. These measurements cover the stated synthetic terrain and rules.
