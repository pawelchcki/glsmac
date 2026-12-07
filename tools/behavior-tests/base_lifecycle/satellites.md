# Orbital contributions to base intake

The 1,676 cases of `base_lifecycle.orbital_output.v1` measure the four working intake rows in GOG Alien Crossfire 2.0. The first three rows hold whole nutrients, minerals and energy contributed by the owning faction's Sky Hydroponics Labs, Nessus Mining Stations and Orbital Power Transmitters. The fourth row is an unused intake slot. Its value is sampled even when the faction has Orbital Defense Pods.

## Fixture and observation point

Each case starts with a restored PE image and CPU state. Ten base slots occupy a flat 32 × 16 staggered map, with no vehicles. The selected base belongs to a human faction (slot 1–7), has a population of 1–127, and either has an Aerospace Complex or has no facilities. Inputs give independent faction inventories for all four orbital types, from zero to a synthetic high of 1,024. A different faction has a distinguishable fixed inventory of 19/23/29/31. Each Secret Project independently takes one of four positions: unbuilt, at the selected base, at a different base of the same faction, or at a rival base.

The adapter enters the original `base_yield` function at 0x004E80B0. The map and base fixtures let its initial `farm_compute` call return normally. The four intake rows start at distinct negative sentinels. The observation reads all four rows at 0x004E824B after the original has written them and before worked tiles or specialists contribute. The adapter installs no stubs.

## Boundaries and findings

For a size-seven base with orbital counts 5/7/9, the recorded contributions are 3/4/5 without support, and 5/7/7 with an Aerospace Complex. An owned Space Elevator or Cloudbase Academy at a different base also yields 5/7/7. Changing the host to a rival leaves the base at 3/4/5. These comparisons exercise the same base population and orbital counts.

Single-resource sweeps include odd and even inventories on both sides of the population and twice-population boundaries. At population seven without support, 12, 13 and 14 nutrient satellites give 6, 7 and 7 nutrients respectively. Defense-only inventories give zero in all four rows. Mixed-resource cases cross facility and project ownership for every playable faction slot.

These are city production contributions at the start of yield accounting. Satellite construction, launch limits, defense interception, terrain, worked tiles and end-of-turn resource transfers lie outside the interval.
