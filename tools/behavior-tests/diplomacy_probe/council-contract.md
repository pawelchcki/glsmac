# Planetary Council vote weights and candidate eligibility

The `diplomacy.council_votes_and_eligibility.v1` contract observes the integer vote
weight and election-eligibility predicate for each of the seven faction slots.
The runner calls `council_votes(faction)` and `eligible(faction)` on the same
synthetic world. Each call starts a fresh Unicorn instance with read-only game
state. Calls from `eligible` into `council_votes` execute the original helper.

| Input | Meaning |
| --- | --- |
| `bases` | Ordered list of up to 16 `[owner, population]` pairs. Owners are slots 1–7. Population is 1–127 citizens per base. An empty list describes a world with no bases. |
| `empath_guild_base`, `clinical_immortality_base` | Zero-based indexes in the base list for the respective Secret Projects. −1 means the project has no site. Both can occupy one base. |
| `expansion` | Boolean expansion-enabled game setting in the pinned Alien Crossfire executable. |
| `aliens` | Faction slots with the ALIEN rule flag. All remaining slots have a zero rule-flags field. |
| `living` | Faction slots whose active bit is set. This fixture field is independent of base ownership, allowing the direct helper to be queried for an inactive slot. |
| `vote_rules` | At most one row per faction, containing `faction` and an ordered `multipliers` list of one to eight synthetic VOTES values (−1 through 4). An omitted faction has zero bonus entries. |

The result field `factions` contains seven records in ascending slot order.
Each record has the queried `faction`, integer `votes` in council votes and
boolean `eligible` from the native predicate. Every slot is queried, including
inactive slots and slots with no bases. A positive eligibility result describes
the direct call for that slot. Actual council attendance and the election
interface can apply additional filters.

| Case family | Worlds | Coverage |
| --- | ---: | --- |
| Population and projects | 567 | Nine populations across two bases of one owner, absent/domestic/foreign sites for both projects independently, and seven VOTES configurations |
| Living roster | 384 | All 128 living masks, with an all-human roster or an alien in the highest-population slot under either expansion setting |
| Rank boundaries | 175 | Two rivals independently take populations 3–7 around a population-5 faction, rotated through every slot |
| Additional boundaries | 5 | No bases, both projects at the final base, sixteen high-population bases, several owners with different rule lists, and an all-alien roster |

In the recorded population-1 matrix, faction 1 has a second base of size 4.
Its observed weight is 5 with both projects absent, 7 with its own Empath Guild,
10 with its own Clinical Immortality and 14 with both. With both projects and
two VOTES entries of 2 and 3, it has 84 votes. In the rank cases a population-5
faction is eligible against rivals of 5 and 6. With rivals of 6 and 6, its
eligibility is false. In the empty-base case all seven returned weights are
zero and all seven direct eligibility predicates are true.

The recording covers vote strength and the two-candidate ranking predicate.
Proposal prerequisites, time to next session, ballots, bribery, diplomatic
relations, incumbent powers, session attendance and election outcomes remain
outside its scope. The expansion-off cases still use the GOG SMAX 2.0 binary.

[Generator](../generate_diplomacy_probe_council.py) · [Inputs](../cases/diplomacy-probe-council.json) · [Recorded observations](../observations/smacx-gog-2.0-diplomacy-probe-council.json)
