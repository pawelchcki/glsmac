# Governor and specialist decisions

Classic returned the same complete outputs as SMAX on all 1,640 specialist competitions and 1,620 worker assignments. With one citizen, zero upkeep and two nutrients required per citizen, Discover works the east solar square and the base takes in 3 nutrients, 2 minerals and 4 energy. Conquer works the north forest, giving 3 nutrients, 3 minerals and 2 energy. The two fixtures change only the governor priority. [Shared input and output definitions](../ai_strategy/governor.md)

| Classic call | Fixture | Recorded fields |
| --- | --- | --- |
| `best_specialist` at `0x4F98E0` | Owner, population, size threshold, technology mask and seven specialist rows in prerequisite, economy, psych, labs order. The grid exercises ties, availability, all ordered slot pairs and all 128 ownership masks. | Selected zero-based slot, including the original return for an empty eligible roster |
| `base_yield` at `0x4FD650` | One base at (12, 8) on a flat 24 × 16 staggered board. The center starts worked. Fixtures vary background terrain and four surrounding tiles, governor priorities, food demand, support, satellites, project status and starting doctors. | Worked mask and absolute tile coordinates in original order, specialist count, packed slots decoded in order, specialist adjustment, nutrient/mineral/energy intake per turn, intermediate ecology value and raw base flags |

Each worker call starts with no vehicles, built facilities or completed projects. The base and resource rules are synthetic. Recording ends on return from worker assignment, before subsequent production, ecology and psych processing. Doctor demand during riot diagnosis and the full governor turn remain outside these fixtures. [Classic adapter](governor_original.py) · [Generator](../generate_classic_smac_ai_governor.py)
