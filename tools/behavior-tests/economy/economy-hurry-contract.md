# Human base hurry quote and confirmed payment

`economy.base_hurry.v1` observes an eligible human base in single-player SMAX. Each case constructs a fresh fixture at base ID 0. The original base window computes a full quote, including the production target in minerals. Payment cases then execute the original debit and stock update with that same quote and base state.

## Inputs

| Field | Meaning and supported values |
| --- | --- |
| `item` | Signed production ID. Predefined units 0 or 1, ordinary facilities −1 or −7, orbital facility −68, or secret projects −70, −101 or −106. |
| `cost_rows` | Synthetic item price, 1–32 production rows. The selected unit has a predefined design, ordinary weapon and no prototype surcharge. Facility and project rows come from the selected synthetic record. |
| `minerals` | Initial accumulated whole minerals, 0–1024, at most the original target. Exact completion permits a quote-only probe. |
| `industry`, `map_size_level` | Effective human INDUSTRY rating −8 through +8 and stock map-size index 0–4. The mineral rule factor is 10. |
| `faction_id`, `difficulty` | Selected human faction slot 1–7 and difficulty index 0–5, set in both global and faction fixture state. These cases measure the human base window path. |
| `early_threshold` | Rules value for the early-production threshold in whole minerals, 0–40. |
| `faction_hurry_percent` | Selected faction's hurry price setting, 10–300 percent. |
| `voice_built` | Whether the global Voice of Planet project slot identifies a completed base. |
| `credits` | Treasury before the quote, 0–1,000,000 energy credits; reserved credits are zero. |
| `payment` | JSON null stops at the quote. The string `full` selects an affordable positive quote. An integer 0–1,000,000 supplies the confirmed partial-payment dialog result, at most the full quote. The fixture accepts a value above the available treasury to exercise the handler's own limit. These cases bypass dialog input controls. |

## Outputs

| Field | Units or meaning |
| --- | --- |
| `full_cost_energy` | Original full quote in integer energy credits, before any submission. |
| `target_minerals` | Total whole minerals needed to finish the selected item. |
| `accumulated_minerals` | Base mineral stock after the last observed stage. |
| `energy_credits` | Selected faction treasury after that stage. |
| `partial_hurry_flag` | Value of the base's partial-hurry state bit. This bit starts clear. |

The matrix crosses item families with zero stock, the early-production and project boundaries, one mineral remaining and exact completion. Other cases vary INDUSTRY, map size, human difficulty, faction slot and price, Voice of Planet, early threshold, full funding and partial amounts. Two Formers fixtures also reproduce the existing first-city UI observations: a 32-credit quote at 9 minerals, 11 minerals after a 10-credit payment, and 16 after full payment.

## Execution and exclusions

The adapter accepts only the pinned GOG Alien Crossfire 2.0 executable. It enters the quote region of `BaseWin::hurry` after base selection and eligibility checks. Price calculation calls the original mineral cost factor and, for units, the original vehicle cost helper. A successful confirmation resumes at the full or partial transaction entry and stops after the base and treasury stores. The adapter retains the quote, stack locals and synthetic game records between these stages.

Candidate agreement, the Windows dialog, availability and cancellation, base recomputation, another payment in the same turn, subsequent production completion, networked transactions, AI spending, custom unit prototype surcharges and difficulty-dependent AI pricing are outside this contract. The two Formers cases use calibrated synthetic row counts. The remaining records exercise the specified artificial prices and faction settings.
