# AI fleet-upgrade decision and effects

`ai_strategy.fleet_upgrade.v1` offers one design replacement to a computer faction through the original `upgrade_prototype` entry (`0x004EFE80`). The fixture calls it with the actor slot, target design ID, source design ID and a final argument of zero. It records acceptance together with the changes to energy credits, designs, vehicles, counts and production queues. The original `upgrade_cost`, `do_upgrade` and ability queries execute when reached. Selecting designs to propose, human confirmation, automatic pruning of unrelated designs and full faction upkeep are outside this contract.

## Inputs and initial state

| Input | Meaning |
| --- | --- |
| `faction` | Computer-controlled slot 1–7. The next playable slot cyclically is the single human and displayed player. |
| `credits`, `human_credits` | Independently initialized energy balances, 0–10,000 credits. |
| `human_rank`, `difficulty` | Human faction's stored ranking, 0–7, and global difficulty, 0–5. Both first-player and last-player ranking globals identify the sole human. |
| `tech`, `power` | Actor's AI technology and power priorities, independently 0 or 1. Its wealth priority is zero. |
| `count`, `morale` | Number of actor vehicles using the source design (0–4) and initial morale of every vehicle (0–6). |
| `rows`, `prototyped`, `defender` | Target's stored cost byte (0–15 mineral rows), initial prototyped flag, and defense plan (2) or offense plan (0). |
| `source_trained`, `target_trained` | Trained special ability on each design. |
| `nano_factory` | Actor base 0 owns the Nano Factory, or the project is unbuilt. |
| `source_predefined` | Source is general design ID 1, or actor design ID `64 × faction + 1`. Target is always `64 × faction + 2`. |

Both designs begin active. The source begins prototyped. Each has the same chassis, weapon and armor with unit chassis speed and unit component costs, and reactor level 1. The source costs one mineral row. The roster starts with all actor source vehicles, then one actor target vehicle and one human source vehicle. Each faction's active counters exactly match the roster. The fixture varies the target's prototyped bit independently of that control vehicle. This includes synthetic pre-prototype states.

One base per side holds the ordered queue `[source, -3, target, source]`. The negative entry is a facility. The actor owns the first base. The actor has no faction-rule abilities, and game-state flags start at zero. No Windows services or UI callbacks participate.

## Outputs

`accepted` is the boolean return. `credits` and `queues` have actor then human order. `unit_counts` retains both sides' active counts, with source then target in each pair. `design_flags` reads the two complete 16-bit prototype flag words, also source then target. `vehicles` lists every vehicle in initial roster order with its current owner, design ID and morale.

In the recorded one-source-vehicle fixture with two target rows, the actor declines at 151 credits and accepts at 152. Acceptance leaves the actor with 132 credits, replaces both source occurrences in its queue, and leaves the human queue and treasury unchanged. Other cases cover larger fleets and empty source fleets, the trained ability and morale limits, predefined and custom sources, Nano Factory ownership, prototype surcharges, defense plans, and the human rank/difficulty inputs.
