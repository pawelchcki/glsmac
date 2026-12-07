# Expansion faction abilities, psych and technology decisions

Each case of `smax.faction_rule_effects.v1` supplies synthetic records to the pinned SMAX executable. The faction slots are configurable. The Pirates' FREEABIL, the Free Drones' NODRONE, the Cult of Planet's WORMPOLICE and the Progenitors' ALIEN flag can each be tested independently. The [technology contract](faction-tech.md) describes the Data Angels sharing and Cybernetic conquest operations in the same suite.

## Effective prototype abilities

The `ability` operation queries `has_abil` at 0x005BF1F0. Its boolean return is recorded as `has_ability`. A FREEABIL row can reach the original `has_tech` predicate at 0x005B9F20. This contract ends at the ability query, before any unit action, Workshop restriction, mission roll or ship capture.

| Input | Meaning |
| --- | --- |
| `design`, `weapon` | Prototype index 0–511 and weapon component 0–25. The first 64 designs are shared. Each following group of 64 belongs to one playable slot. Weapon 21 is the probe module. |
| `alien` | The design owner's Progenitor rule flag. |
| `installed`, `query` | Distinct ability slots 0–28 in ascending order. These set the design's stored mask and the caller's requested mask independently. An empty list represents a zero mask. Deep Radar is slot 1, Marine Detachment 26 and Algorithmic Enhancement 28. |
| `free_rules` | Ordered list of zero to eight faction bonus rows. A null is an unrelated rule. Each FREEABIL row selects a distinct ability slot and a technology gate. |
| `gate` | `always` and `never` provide prerequisites −1 and −2. Other gates use enabled technology records belonging to the owner (`known`), another playable slot (`rival`) or nobody (`unowned`). `disabled` supplies a disabled technology row marked as owned. Marine Detachment uses technology 80 (Adaptive Doctrine). Other abilities use their slot index as a synthetic technology ID. |
| `nethack_owner` | −1 when Nethack Terminus is absent. Otherwise base 3 hosts the project, with owner 0–7. |

The corpus covers every ability slot and technology gate, design block endpoints, the eight faction-rule positions, forward and reverse row order, and project ownership across all seven playable design owners. Probe weapons have neighboring weapon controls. In the faction-6 probe fixture with an owned Nethack Terminus, the executable granted a query for Algorithmic Enhancement alone and declined the combined query for Algorithmic Enhancement and Marine Detachment.

## Native police and drone suppression

The `psych` operation calls `base_psych` at 0x004EA540 with base 0 current. Input `faction` (1–7) is the human owner and original owner of the only base. Its square is at (0, 0) on a 4×4 map. Input `population` is 1–32 nonspecialists. `difficulty` is 0–5, `police` is the pending POLICE rating (−5 to +5) and `psych` is 0–32 whole psych points already available. The map-area statistic is 56, faction base count is one, pending EFFIC and TALENT are zero, and there are no secret projects, pacifism units, assimilation or nerve stapling.

`nodrone` sets the NODRONE rule argument (1–4), with zero omitting the row. The stock Free Drones argument is 1. `wormpolice` sets the Cult's faction flag. `brood_pit` physically installs the Brood Pit on the base. These fields vary independently. `garrison` lists zero to eight vehicles, in stack order. Each vehicle belongs to the base owner. The named Scout Patrol, Mind Worms, Spore Launcher, Isle of the Deep and Locusts of Chiron use their stock design slots, plans, weapons and chassis. The synthetic sea and air psi defenders use defense plan 2, and the synthetic police infantry carries Non-Lethal Methods.

`psych_rows` contains five ordered snapshots of talents, drones and superdrones, in citizens. The rows cover initial conditions, psych spending, facilities, police or pacifism, and final adjustments. `final` is a separate read of the three base counters after the function returns. Superdrones count within the drone total. The contract ends before a riot, golden age, production update or turn transition.

For the size-12 Transcend base, NODRONE 1 reduced the first row from 11 drones to 10. With one Mind Worm and POLICE 0, WORMPOLICE reduced the police row from 10 drones to 9, while the initial row stayed at 11. Under the same conditions the stock Isle of the Deep left 11 drones, and the synthetic sea psi defender left 10.

[Cases](../cases/smax-expansion-factions.json) · [Observations](../observations/smacx-gog-2.0-smax-expansion-factions.json)
