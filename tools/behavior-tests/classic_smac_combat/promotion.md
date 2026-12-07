# Classic promotion, monoliths and withdrawal

All 1,929 Classic observations match the complete SMAX outputs for the same public inputs. Forty-eight additional SMAX fixtures equip a defender with Dissociative Wave. The Classic generator excludes them and the adapter rejects that ability. The five actions use independent synthetic worlds. The recorder starts two adapter processes and each creates a fresh CPU and fixture for every case. [Generator](../generate_classic_smac_ct_promotion.py) · [Classic recording](../observations/smac-gog-classic-ct-promotion.json) · [Shared fixture definitions](../combat_tactical/promotion_contract.md)

| Action | Cases | Entry and measured state |
| --- | ---: | --- |
| Victory promotion | 462 | Call effective morale, `promote` at `0x51A2F0`, then effective morale on the same vehicle. Read stored level, damage, movement spent, state and final RNG seed. |
| Monolith | 344 | Query `want_monolith` around a full nonlocal visit at `0x58FF20`. Read the unit, tile improvements and the owner's remembered improvements. |
| Withdrawal eligibility | 790 | Run the battle eligibility block at `0x51CF7E` through `0x51D127`. Record both speed returns in road movement units and the damage countdown in hit points. |
| Withdrawal trajectories | 214 | Carry that countdown into the original headless round loop at `0x51D2BE`. Read cumulative damage after every hit, the relocation or zero-HP checkpoint, both units and the final world occupancy and seed. |
| Stack ordering | 119 | Call `veh_promote` at `0x5D83B0` for every selection in every permutation of one to four vehicles. Read all positions, morale, links, lift state and tile occupancy. |

Victory and monolith cases vary morale, weapon or plan, faction and social bonuses, home base and seed. The victory grid also varies project ownership and missile status. First-person dialogs and map windows are outside the nonlocal monolith visit. Synthetic ASCII morale names and one initialized CRT thread supply the formatter and RNG environment. The original code performs the promotion, healing, RNG updates and tile writes. In `late-visited-8`, the level-2 unit reaches level 3 and both the actual and remembered tile lose the monolith improvement.

Eligibility uses a flat 4×4 world with faction 1 attacking faction 2. Speed uses three movement subunits per tile. The grid varies triad, reactor, current damage, order, base/bunker/airbase, stack length and Comm Jammer. In the control `screen-1-0-1-open-0`, speeds are 3 and 6 with a zero countdown. In the SMAX-only counterpart `screen-1-1-1-open-0`, Dissociative Wave changes the countdown to 5.

The trajectories start with the supplied offense, defense and unit damage weights after eligibility. The 10×8 world contains an infantry attacker at (2,4) and one land defender at (4,4). Mask bits 1, 2 and 4 place the named obstacle northeast, east and southeast of the defender. At seed 0, the speeder in `escape-water-0-0` retreats east on its fifth damage point. With all three squares underwater it stays at (4,4) and reaches ten damage. The archive ends at completed relocation or before casualty removal. Naval relocation, marine detachment and complete battle cleanup are outside these probes. [Asset-free regressions](../test_classic_smac_ct_promotion_original.py)
