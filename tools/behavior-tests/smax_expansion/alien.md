# Progenitor subspace-generator census and Council convening

The `smax.progenitor_generators_and_council.v1` contract queries each of the seven playable faction slots. Its 1,923 worlds cover two decisions that use the ALIEN rule flag shared by the Manifold Caretakers and Manifold Usurpers. A slot represents a Progenitor when its bit is set in `alien_mask`. The inputs assign neither a faction name nor a stock faction number. Bit 1 addresses player slot 1 and bit 7 addresses slot 7.

### Installed generators

For `operation: "generators"`, `minimum_population` is the generator's minimum base size in citizens (1–999). Each entry in the ordered `bases` list supplies `[owner, population, facility_bits]`. There are zero to 24 bases, owner slots 1–7 and populations 1–127. The low three bits request facilities 39, 40 and 41 in that order. Facility 40 is the Subspace Generator. The neighboring IDs test that an adjacent installation cannot stand in for it. Other base fields and facilities are zero.

The original generator census executes twice for each faction. One call receives a writable counter initialized to −123 and returns `active`. Its counter after return becomes `undersized`. An independent call receives a null pointer and returns `active_without_counter`. All three outputs count bases. The executable's facility-bit lookup runs inside the census. This observes the progress counted towards the alien victory condition. Triggering victory, declaring an individual or cooperative winner, and presenting the end sequence are outside this contract.

| Case family | Worlds | Variables |
| --- | ---: | --- |
| Alien roster | 128 | Every assignment of seven ALIEN flags on the same 21-base map |
| Installed sites | 256 | Every installation pattern across eight bases, including mixed owners, undersized, exactly sufficient and larger bases |
| Population and facility boundaries | 504 | Nine thresholds from 1 to 999, seven ownership rotations and all eight adjacent-facility combinations |
| Empty and long census | 2 | No bases, and a single owner with 24 generator sites at successive populations |

In the 24-site world, slot 7 has one installation at each population from 1 through 24. With the threshold set at 10, both calls returned 15 active generators and the writable counter ended at 9.

### Permission to convene the Council

For `operation: "convene"`, each slot calls the original convening predicate with its message-display argument set to zero. The only output per slot is `can_convene`, a boolean. Each call starts from its own fresh state, including calls for inactive slots. The output of both operations is a `factions` list ordered by slot, with explicit `faction` identifiers.

| Input | Meaning |
| --- | --- |
| `living_mask`, `human_mask` | Living and human-controlled player slots, respectively. Human control and the ALIEN faction rule are independent. |
| `current_player` | Slot of the map window owner, 1–7. |
| `guild_owner` | 0 for an absent Empath Guild, or the owner slot of its base (1–7). |
| `commlink_masks`, `alternate_contact_masks` | Seven directed rows in player order. A set target bit supplies treaty status 0x8 or 0x08000000 respectively in that direction. Self links are excluded. Both statuses can coexist. All other treaty bits are zero. |
| `sunspot_turns` | Remaining duration, 0–99 turns. |
| `disable_council`, `editor`, `omniscient` | Scenario rule and view flags. |
| `pbem`, `session_pending`, `multiplayer` | Independent play-by-email, pending Council session and multiplayer flags. Synthetic combinations allow each condition to be tested separately. |

| Case family | Worlds | Variables |
| --- | ---: | --- |
| Contact rosters | 384 | All 128 alien rosters under empty, missing-next-neighbor and complete directed contact graphs |
| Individual links | 294 | Every ordered pair of distinct slots with seven configurations of contact, living status, ALIEN flag and project ownership |
| Convening modes | 320 | Two current players, five human-control masks and 32 scenario or multiplayer settings |
| Sunspots and pending sessions | 35 | Three durations, three Guild configurations and all four PBEM/pending combinations, with the shared baseline already in the roster sweep |

When slot 1 lacks contact with slot 7, the original denies slot 1 permission and allows all six other callers. Giving the Guild to slot 1 restores its permission. Giving the Guild to slot 7 leaves slot 1 blocked. With complete contacts but ALIEN flags on slots 1 and 7, only slots 2 through 6 can convene.

The convening call ends before the Council opens. Election candidates, vote weights, proposed resolutions, session timing after a meeting, player-facing messages and results of elections are separate behaviors.

[Inputs](../cases/smax-expansion-alien.json) · [Generator](../generate_smax_expansion_alien.py) · [Repeat-2 observations](../observations/smacx-gog-2.0-smax-expansion-alien.json)
