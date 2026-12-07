# Growth, happiness and production transitions

`base_lifecycle.growth_and_upkeep.v1` contains 3,230 independent cases against GOG Alien Crossfire 2.0. An input selects one of four operations. Each operation measures a particular point in a base update. The operations do not represent four consecutive events in one turn.

## Nutrient accounting and growth · 1,690 cases

Base slot 0 belongs to human faction 1. Its input specifies the population, initial accumulated nutrients, current gross nutrient intake, social GROWTH, active Golden Age bit, Children's Creche, Hab Complex and Habitation Dome. Cloning Vats may be unbuilt, owned or at the rival base. An objective input sets the base's scenario objective flag. The fixture uses two nutrients per citizen, hab limits 7 and 14, cost factor rule 10, standard map-size cost level, and no supply convoys. It varies initial food independently of the synthetic map.

The adapter calls `base_nutrient` at 0x004E9B70, measures effective growth, consumption, surplus and stored nutrients, and obtains the base-specific cost factor with the original call used by growth. It then enters `base_growth` at 0x004EF1C0. The `threshold` field samples the computed food box size in whole nutrients. It is null on the early starvation path. Read-only hooks capture population and stored nutrients at the events recorded in `events`. These include the ordinary-growth and boom refreshes, the growth-rating floor, the hab-limit notice, the shortage search and the starvation decrement path. A starvation event samples immediately before the decrement. Each case then reports its final population, surplus, storage and exit point.

The two-base, 16 × 16 map has arid land and two occupied base squares, starting base-square yields 2/1/1, no vehicles and no additional income rules. The incoming gross nutrient fixture can differ from the income the game calculates on this map. A post-growth refresh runs the original support, yield, nutrient, mineral and energy routines. This distinction matters for rollover. With size three, social GROWTH zero, surplus two and 39 stored nutrients, the city stays size three and ends with 41. At 40 stored nutrients it reaches size four, resets storage to zero before the refresh, then ends with surplus −6 and storage −7 in this fixture.

At effective GROWTH six, a size-four base with surplus one stays size four. With surplus two it reaches size five through the boom path and retains its seven stored nutrients. Children's Creche and an active Golden Age bring an initial rating of two to six together. Owned Cloning Vats trigger the boom path even in the recorded rating −3 case. A rival project leaves that case on the ordinary path. Some stock values and high populations intentionally exercise overfilled or otherwise atypical saved positions.

When starvation reduces the city to zero the trace ends at the original call to remove the base. Other growth cases reach the original return. `popup_requests` records ordered original message keys at the notification boundary. The adapter supplies the display sinks for popup publication, tile redraw and formatted text parameters. Growth decisions and post-growth simulation execute in the original.

## Golden Age and riot · 856 cases

Inputs give population, talent and drone totals, prior Golden Age and riot bits, nerve-staple duration and Telepathic Matrix ownership. The totals never exceed the population. The adapter enters `base_drones` at 0x004F5CE0. It records both resulting bits, the popup request keys and whether execution reached the riot handler's flag write. The riot path ends immediately after that write. The other paths end at the routine's return instruction.

The cases exercise the size-two/size-three boundary, even and odd half-population thresholds, drone–talent ties and one-citizen differences, and existing states ending or persisting. At size three, two talents and zero drones start a Golden Age and request `GOLDENAGE`. Dropping to one talent with the age already active clears it and requests `GOLDENAGEOVER`. These are decisions from supplied mood totals. The [specialist contract](specialists.md) independently measures how actual job income changes mood. Riot damage, faction defection and rendered dialogs occur beyond this endpoint.

## Stockpile Energy · 300 cases

The original tail of `base_energy`, from 0x004EC32F to 0x004EC39A, checks the current queue item, last production item, signed mineral surplus and Planetary Energy Grid host. The incoming economy total is 17. The returned `economy` is the base's economy total in whole energy credits after the contribution. With surplus three and both items set to Stockpile Energy, economy becomes 19 without the Grid and 20 with an owned Grid. The matrix includes zero and negative production, successive odd and even surpluses and one-turn queue changes. Treasury settlement is outside this calculation.

## Colony Pod population cost · 384 cases

The adapter enters the completed-unit population check in `base_production` at 0x004F13EA with a declared prototype and faction frame. The original reads the plan, storage, population, faction difficulty (0–5) and scenario objective status. Pod and ordinary-unit cases cover one to fifteen citizens and negative, zero and positive storage. The output reports population, storage and whether the original reached the base-removal call. At size one and −1 storage an ordinary non-objective pod city clears storage and survives on difficulty one. On difficulty two its population reaches zero. The observation begins after unit creation and ends before further production processing or the actual city deletion.
