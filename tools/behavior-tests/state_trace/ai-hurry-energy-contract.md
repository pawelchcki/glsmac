# Original rival hurry spending and energy collection

This case repeats the [seeded Gaians/Citizen opening](ai-opening-contract.md)
from the first city through settled MY2103. It keeps the normal Hold and Turn
Complete inputs and all seven factions. Each checkpoint independently reads all
seven faction treasuries in addition to the world fields of the
[later opening trace](ai-later-opening-contract.md). The original game supplies
both decisions without a balance or project fixture.

## Observed spending

In native turn 2, base upkeep calls `base_hurry` for each rival. Morgan and Sparta
reach the original mineral and energy stores. The observed queue and minerals
remain in the same city through the call and at the next settled checkpoint.

| Faction | Current project | Stored minerals across the hurry store | Credits before and after the debit | Following base collection | Settled credits |
| --- | --- | --- | --- | --- | --- |
| Morgan | Synthmetal Sentinels (256) | 6 → 8 | 111 → 104 | +2 | 106 |
| Sparta | Scout Rover (320) | 6 → 6 | 11 → 10 | +1 | 11 |

The Spartan mineral store writes the existing value, even though the energy
store charges one credit. The observed mineral stock and queue persist through
the settled MY2103 state. The observed credit collections and hurry debits
reconcile all seven factions' balances across the round. The human Gaian
`base_hurry` and collection are observed in native turn 3.

## Observation

The pinned [original debugger launcher](ai-first-round-order-contract.md) arms
only after Hold at the MY2102 Turn Complete checkpoint. The helper verifies the
base-upkeep call target and saved return stack. It binds each transaction to the
current base table slot, pointer, owner, position and queued project. It reads
native state on each side of the verified mineral store, treasury debit and
base economy credit store. The collector's amount matches the native base
economy total. Project names come from loaded original unit definitions through
the stable world reader. The 25 ordered events appear under
`hurry_energy_trace.events` at `year-2103`.

The original hurry cost calculation, the reason either faction reaches its
spending branch, additional city and commerce conditions, facility maintenance
calls, later rounds, and elapsed time remain open.

Select `cases/ai-hurry-energy.json` with the [opening capture dependencies](ai-opening-contract.md#capture)
and use `-m state_trace.ai_hurry_energy_original` for the reference command. Keep
debug diagnostics and fresh runtime artifacts outside the checkout. The reference
runner requires two matching independent executions.
