# Facility upkeep, forced liquidation and availability

`base.facility_upkeep.v1` records a `fac_maint` quote at `0x004F6510` for each installed facility, in ascending ID order. It then executes `base_maint` at `0x004F65F0` in a fresh machine with the same initial conditions. The first reached checkpoint is either the final return instruction or the first liquidation after the refund reaches the treasury and before the notification. Every quote, charge, rounding carry and removed facility is observed in the original executable.

| Input | Fixture |
| --- | --- |
| `owner`, `base_id` | Human faction 1–7 and active base slot 0–7. A distinct base slot holds any project. |
| `facilities` | Up to eight distinct ascending IDs 1–41. Each row supplies the synthetic table upkeep in energy credits (0–16) and build cost in rows (1–64). All other physical facility bits start clear. |
| `bonuses`, `has_prerequisite` | Ordered starting-facility or free-facility faction rules and their target IDs. Every facility has synthetic prerequisite technology 5 with no prerequisite technologies of its own. Its ownership bit is controlled. |
| `best_reactor`, `difficulty` | Available reactor technology level 1–4 and faction difficulty 0–5. The original best-reactor and technology queries run for the Command Center. |
| `project`, `carry` | Self-Aware Colony is absent, in a different base of the active faction or in a foreign base. The starting half-credit carry is independently set or clear. |
| `credits`, `current_item`, `industry` | Initial treasury 0–1,000, signed current production item −41 through 63 and faction INDUSTRY −3 through +5. Negative items denote facilities. Refunds use the human custom-map cost factor with both resource rules set to ten. |

The faction's accumulated maintenance starts at seven credits so an overwrite is distinguishable from an addition. Output includes the quote list, final treasury, accumulated maintenance, carry, installed IDs and checkpoint. Of the 825 upkeep cases, 795 reach the return and 30 reach the first refund.

With a three-credit Network Node, an owned Self-Aware Colony and a clear carry, the treasury fell from 40 to 39 and the carry became set. Starting with the carry set produced 38 credits and a clear carry. The quote remained three in both cases. In a separate zero-treasury fixture, automatic liquidation of an eleven-row Network Node left 132 credits at INDUSTRY −2 and 77 at INDUSTRY +3. With the same facility under construction, the original instead reached its return with the facility intact and zero credits.

Voluntary scrap commands, refunds after the first notification and subsequent bases or turns remain open.

## Ordinary facility availability

The additional 522 cases use `query = "availability"`. They measure the original prerequisite decision and a bounded base-eligibility decision for ordinary facility IDs 1–41 in the pinned SMAX executable. All 41 IDs appear with no technology prerequisite, a known technology, an unowned technology and a disabled technology whose ownership bit is set. Other matrices cross physical installations, queue prefixes, neighboring water, the expansion flag, the faction alien flag and twelve projects hosted by the querying faction or a rival.

**Execution boundary.** Each query starts at the 32-bit cdecl `facility_avail(facility_id, faction_id, base_id, queue_count)` entry, `0x005BA0E0`, with a real synthetic caller frame, ordinary facility ID, faction 2 and base 0. For the 82 early technology rejections the entire call executes to its return. For the remaining 440 cases the result is a composed query. Execution reaches `0x005BA200` after the original has prepared its registers, stack frame and faction-record offset. The adapter continues on that same machine at `0x005BA241`. The omitted interval `[0x005BA200, 0x005BA241)` normalizes a faction filename using USER32's `CharUpperA` and compares it for a restriction on project IDs 101 and 102. Ordinary facility IDs lie outside those branches. At the second entry, the instructions consume the original facility ID, faction ID, base ID, queue count, saved registers and local faction offset. The scratch string and string comparison result are outside the base-rule inputs. Both paths execute an original return, check the caller stack pointer and record the original boolean in EAX. The adapter supplies no Windows return value.

**Fixture and output.** The faction rule table controls the alien flag. The game is at difficulty 3 with ordinary scenario rules. The query accepts at most eight installed IDs and eight queued facility IDs. The queue-count argument selects the visible prefix, including zero. The active base stands at (4,4) on a flat 8×8 map. The inland fixture has land in every square. The coastal fixture has one adjacent water square at (6,4). The ocean fixture has water throughout. The lake fixture has water only at the base center. The original `is_coast` reads its pinned neighbor tables. Project slots are absent unless the input assigns a project to the separate own or rival base. Project ownership controls eligibility in this query. The recording measures neither construction effects nor free-facility installation.

Each row records `available` and a checkpoint. Of the 440 `base_rules_return` rows, 283 returned true and 157 returned false. The 82 `prerequisite_return` rows all returned false.

| Recorded query | Availability |
| --- | --- |
| Naval Yard without a local installation, inland / adjacent water / all ocean / isolated water center | false / true / true / false |
| Aquafarm with adjacent water, expansion flag clear / set | false / true |
| Command Center with Command Nexus in a separate own / rival base | false / true |
| Geosynchronous Survey Pod without an Aerospace Complex, own / rival Cloudbase Academy | true / false |
| Habitation Dome with Hab Complex installed / inside queue prefix / beyond queue prefix | true / true / false |
| Subspace Generator with expansion enabled, ordinary / alien faction flag | false / true |

The expansion flag is a controlled SMAX global. All recordings use the SMAX executable. Project construction, headquarters relocation, production-list UI and scenario-specific project restrictions lie outside the ordinary-facility query.

[Cases](../cases/units-facilities-upkeep.json) · [Observations](../observations/smacx-gog-2.0-units-facilities-upkeep.json)
