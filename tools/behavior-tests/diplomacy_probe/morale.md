# Probe team morale and published mission rates

`probe.morale_and_mission_rates.v1` follows a pair of helper calls used by the
original probe action dialog. Each case executes `morale_veh` on a probe team,
then passes its observed return directly into `success_rates` as the morale
argument. Both calls run from their entries to cdecl return in fresh, bounded
Unicorn instances. The rate call runs the original facility-bit lookup,
integer formatter, string concatenation and dialog parameter publication.
The project, ability and technology fixtures use synthetic game state.

## Inputs

| Input | Meaning |
| --- | --- |
| `actor`, `target` | Distinct faction slots from 1 through 7 |
| `unit_morale` | Stored vehicle morale level from 0 through 6 |
| `actor_probe`, `target_probe` | Current signed Social Engineering PROBE ratings from −4 through +4 |
| `telepathic_matrix` | Unbuilt (`absent`), at the actor's base (`own`), or at the target's base (`rival`) |
| `technologies` | Up to four synthetic technology definitions with a unique row ID 0–88, boolean improve-probe flag, 8-bit faction ownership mask and two prerequisite IDs from −2 through 87 |
| `target_base` | No base, an ordinary base, or a base with a Covert Ops Center |
| `algorithmic_enhancement`, `hunter_seeker` | Booleans for the rate helper's preselected mode. The profiles are standard, enhanced, and enhanced against Hunter-Seeker. |
| `risk` | Signed helper argument −1, 0, 1 or 2. Individual missions' choices of argument are outside the contract. |

Vehicle slot 0 uses prototype 1 with the probe plan. The other two
`morale_veh` arguments are 1 and 0, as in the dialog call pair. Undeclared
technology rows have no flags or owners and zero prerequisites. A built
Telepathic Matrix uses base slot 0. A supplied target base uses slot 1 and
only its Covert Ops Center bit is relevant to the call. The formatter publishes
to parse string slot 1. Its gender and plurality slots begin at −1, the language
defaults are zero, and its scratch and destination strings start empty. The
adapter reads the formatter's immutable text from the fingerprinted executable.

## Outputs

| Field | Observation |
| --- | --- |
| `effective_morale` | Integer level returned by the probe branch of `morale_veh` |
| `rate_return` | Signed integer returned by `success_rates` |
| `rate_text` | ASCII text in the published parse string slot. The adapter verifies its agreement with the formatter's scratch string. |
| `parse_gender`, `parse_plurality` | Signed post-call language fields accompanying the string |

For effective morale 3, target PROBE −2, risk 1 and no base, the standard mode
publishes `75%, 60%` and returns 75. A Covert Ops Center changes that case to
`50%, 34%` and 50. Enhanced mode without a base gives `88%, 80%` and 88.
Enhanced mode against Hunter-Seeker gives `37%, 60%` and **18**. The stored
string and return are therefore separate observations. Risk −1 in the standard
fixture publishes `100%` and returns −1.

## Evidence and bounds

The 2,069 unique cases comprise 567 training combinations, 1,260 rate
combinations, 200 technology boundary fixtures and 42 ordered faction pairs.
Training varies every stored morale level, every declared actor rating, all
three project hosts and zero, one or three owned improving technologies.
Technology fixtures distinguish actor, rival and shared ownership, disabled
rows, unflagged rows, and IDs 87 and 88. The rate matrix crosses effective
morale 2–6, seven target ratings, all three base profiles, all three ability
profiles and all four risk arguments.

The frozen evidence comes from two independent captures of GOG SMAX 2.0 using
Unicorn 2.1.4 and pefile 2024.8.26. A third complete execution matched all
2,069 records. Scope ends at publication of the dialog parameter. Determining
the two mode flags from world state, mission eligibility, rendering the
dialog, random mission outcomes, infiltration, detection, casualties, and
Polymorphic Encryption remain outside these observations.

[Cases](../cases/diplomacy-probe-morale.json) · [Observations](../observations/smacx-gog-2.0-diplomacy-probe-morale.json)
