# Probe actions, Council votes and end-game scoring

These five original GOG SMAX 2.0 helpers use independent synthetic fixtures. An observation records one call. The case family and algorithm identify which inputs apply.

## Probe success and dialog text

`world.probe_success.v1` calls `success_rates` at `0x0059EEE0`. The 2,520 cases cross morale 0..6, action difficulty modifier −1..3, six target PROBE ratings from −4 to +4, three base settings and both states of each probe ability/project flag. `target_faction` selects a playable slot 1..7. The fixture writes `probe_rating` into its current social rating field. `base` selects no base, an ordinary base, or a base with a Covert Ops Center. `enhanced` and `hunter_seeker` set the action's Algorithmic Enhancement and target Hunter-Seeker globals directly. The contract starts after the caller has resolved these flags.

`returned` is the helper's signed integer return. `dialog_odds` is the exact ASCII text placed in parser string slot 1. `parse_gender` and `parse_plural` are that slot's integer selectors, with both defaults set to zero. The scratch buffer starts empty. The fixture permits writes only to that buffer, the selected parser slot and selectors, plus the call stack. Original integer conversion, string assembly, parser registration and facility queries all execute. The read-only format fragments come from the fingerprinted executable. The adapter verifies the destination text against the scratch buffer before emitting it.

Negative values and the original percentage formatting are observable. The case `odds-0155` returns 16 and writes `33%, 34%`. The negative-modifier fixture `odds-0000` returns −1 and writes `100%`. This contract has no random draw, mission selection, actual success or probe survival event.

## Base mind-control quote

`world.base_mind_control_cost.v1` calls `mind_control` at `0x0059EA80` for one attacker in faction slot 1 and one target in slot 2. Output `energy_quote` is an integer in energy credits, including the original −1 sentinel for the target Headquarters. The 822 cases cover base location, facility and garrison combinations, population and treasury boundaries, diplomacy, base status and player difficulty.

| Input | Meaning |
| --- | --- |
| `population`, `energy`, `prior_control` | Target base population 1..127, defender's treasury 0..100,000 credits, and attacker's preexisting mind-control counter 0..127. Defender's accumulated corner-market cost is zero. |
| `difficulty`, `human_attacker` | Target faction difficulty 0..5 and attacker's human flag. The target faction is human. |
| `hq` | Defender HQ absent, at the target (2,2), nearby at (3,3), farther away at (18,8), or across the cylindrical seam at (30,2). The map is 32 × 16 in original staggered coordinates. |
| `garrison` | Empty tile, one combat unit, one combat unit with Polymorphic Encryption, or one Former-plan unit with that ability. The vehicle belongs to the target and has no stack neighbors. The target map square, unit and design records agree. |
| `facilities`, `stapled` | Distinct installed facilities chosen from Children's Creche, Genejack Factory and Punishment Sphere. Stapling sets the remaining-turn field to one. |
| `former_owner`, `state` | The attacker previously owned the base if true. Otherwise its former owner is the defender. State is normal, drone riots or golden age. |
| `pact`, `grievance` | Attacker-to-defender pact flag and defender-to-attacker grievance selected from none, revenge and atrocity victim. Other diplomatic bits are clear. |

The original reads the fixture through its own map, base, facility, vehicle stack, ability and distance helpers. The credit quote precedes execution of a probe action. The scope excludes energy debits, subversion of individual units, stacks with multiple vehicles and the economic victory quote.

## Planetary Council votes

`world.council_votes.v1` calls `council_votes` at `0x0052AD30` for `faction` 1..7. The ordered `bases` list contains up to 16 base records with playable owner 1..7 and population 1..127. `guild_base` and `immortality_base` specify the base slots holding the Empath Guild and Clinical Immortality, or −1 for absence. `expansion` controls the expansion flag and `alien` the queried faction's alien flag. `vote_bonus` is −1 for no VOTES faction bonus, or a single VOTES entry with integer value 0..4.

The 1,087 cases include empty rosters, own and foreign bases and projects, odd population totals, expansion and alien switches, and zero and positive multipliers. Output `votes` is the integer weight for the queried faction. Proposal eligibility, ballots cast, pact negotiation and election outcomes are outside scope.

## End-game rating

`score.endgame_rating.v1` calls `get_rating` at `0x005ABFF0`. Inputs are `faction_id` 1..7, selected faction `difficulty` 0..5, `intense_rivalry` boolean, and `score_points` 0..1,000,000 supplied by the caller. Other rule bits are clear. Output `rating_percent` is the whole-number end-game rating in percent. The 288 cases cross all six difficulties and both rule settings with 24 scores, including values on either side of rounding boundaries. Computing raw score points, triggering victory and ranking opponents are separate operations.

## Scenario objective count

`score.scenario_objective_count.v1` calls `num_objectives` at `0x005AC110` in the single-faction mode used by the score calculation. Output `objective_count` is the integer count before score weighting. The selected `faction_id` is 1..7, with `alive` selecting its alive bit. Other playable factions are alive. Initial tally is zero. `energy_credits` supplies 0..1,000,000 credits. Booleans `all_bases`, `count_population` and `count_credits` select the scenario options. `bases` and `vehicles` each hold up to four records with `owner` 0..7 and boolean `objective`. Base rows also have `population` 1..127.

The 336 cases cover empty, owned, foreign and mixed rosters, marked and unmarked records, living and eliminated factions, and the three counting options. Technology, facility, terrain, project and destination objectives, pact accumulation and the final total score are outside scope.

## Reproduction

All five helpers use the checked SHA-256 for the GOG SMAX executable, initialized fixture data and fresh guarded Unicorn instances. The local executable supplies every instruction and any original dispatch table and string constants used by these calls. Regenerate the inputs and capture a separate record from the checkout root.

```sh
python3 tools/behavior-tests/generate_world_faction_actions.py
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --repeat 2 --timeout 180 --cases tools/behavior-tests/cases/world-faction-actions.json \
  --command 'tools/behavior-tests/.venv/bin/python -m world_rules.world_faction_actions_original --exe /path/to/terranx.exe' \
  --output /tmp/smacx-world-faction-actions.json
```
