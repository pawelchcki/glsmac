# Ranked inter-faction commerce

`base_lifecycle.ranked_commerce.v1` measures one base's trade-energy update in GOG Alien Crossfire 2.0. The suite contains 1,173 fixtures. The original computes the faction bonuses, ranks the active base, looks for equally ranked bases in other factions, writes both directions of commerce, and credits the active base's working energy intake.

## Fixture

The position of a row in `bases` is its zero-based game slot. Each row gives the owner (1 through 7) and whole units of gross base energy. `current_base` selects one of those slots. Bases have one citizen and no facilities. Both energy-intake fields start at the supplied gross value. Incoming convoy energy is independently adjustable. Outgoing convoy energy is zero. Cached faction base counts match the roster, including active factions with no bases.

Each faction has a COMMERCE rule, pending ECONOMY rating, count of owned commerce technologies, remaining sanction turns and an alien flag. The technology table has a configurable number of commerce-flagged rows, no other flags and no prerequisite restrictions. Ownership covers the first specified number of commerce technologies for each faction. The global count agrees with the table. These are synthetic data definitions. Shipped technology assignment and the process that changes pending social ratings are outside this fixture.

Each bilateral relation has its own forward and reverse status. The `pact` fixture sets both pact and treaty bits. `pact_bit_only` isolates the pact bit. `atrocity_victim` sets the victim bit in the active owner's relation to that peer. The fixture varies that bit independently of sanctions. The Governor slot and the passage and repeal counts for the Global Trade Pact are independent inputs. The Empath Guild and Planetary Energy Grid can each be unbuilt or at a specific base. Their construction, Governor elections and atrocity adjudication are outside the measured interval.

## Execution and outputs

Each case starts from the restored image and CPU state. The adapter calls the original `tech_effects` (0x005BAE60) for each configured faction and starts `base_energy` at its function entry (0x004EB560). Read-only observation hooks sample the computed rank and the return from the original `base_rank` helper (0x004EB490). The stop at 0x004EB835 precedes the separate alien Energy Grid calculation. The fixture uses no function stubs.

| Field | Units and meaning |
| --- | --- |
| `effective_commerce` | Effective commerce bonus after the original tech-effects calls, in faction-slot order 1 through 7 |
| `current_rank` | Zero-based rank of the selected base among its own faction's bases |
| `partner_lookups` | Actual sequence of calls to rank a peer's bases, with the faction slot and returned base slot. A return of −1 means the requested rank was absent. Skipped peers have no entry. |
| `import_energy`, `export_energy` | Local and partner commerce amounts in whole energy, indexed by faction slots 1 through 7. Both arrays start at −1 so zero values are observable writes. |
| `energy_intake_after_trade` | The active base's working energy intake in whole units after the peer loop |

The matrices include unequal rosters, tied and shuffled base slots, seven-faction rosters, absent peers, directional diplomatic disagreements, governor and council changes, faction COMMERCE and ECONOMY thresholds, commerce-tech ownership, project locations, sanctions and alien flags. The three equal-intake home bases in `rank-layout0-energy0` pair home slots 4, 2 and 0 with peer slots 5, 3 and 1, respectively. Adding 32 convoy energy changes working intake and leaves those pairings intact. In `embargo-victim1-sanctions1-0-alien0-gov-1` the partner lookup succeeds and both amounts are zero. With zero sanction turns the otherwise identical case records two units in each direction.

The endpoint precedes conversion of energy into economy, labs or psych, subsequent upkeep processing and the UI. The record establishes the direct effects of the controlled project ownership fields during this interval. Project benefits applied elsewhere, indirect political effects and changes to either faction's treasury are outside the observations.
