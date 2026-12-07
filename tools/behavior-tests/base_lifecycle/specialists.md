# Specialist selection, upgrades, income and mood

`base_lifecycle.specialists.v1` follows a synthetic human-owned headquarters in GOG Alien Crossfire 2.0. Each case measures the available dialog rows, the original default specialist, the saved assignments after energy accounting, the three income totals, the five mood rows and the ensuing Golden Age decision. The standalone catalog binds the 2,036 cases to their repeat-2 recording.

## Inputs

The seven roles use the following stock expansion CITIZENS values as fixture inputs. The local rules file used to verify those values had SHA-256 `bb01e3ac23793da0a46713f4851d65e63b599c24aef8300ffe45e7e57b332c42`. The technology table enables the five relevant IDs and the owner mask declares exactly the technologies in `known_techs`. The inputs can deliberately describe a newly obsolete or unavailable saved job.

| Role | Prerequisite | Retires at | Economy | Psych | Labs |
| --- | --- | --- | ---: | ---: | ---: |
| Technician | None | Fusion Power (10) | 3 | 0 | 0 |
| Doctor | None | Centauri Meditation (47) | 0 | 2 | 0 |
| Librarian | Planetary Networks (32) | Mind/Machine Interface (41) | 0 | 0 | 3 |
| Engineer | Fusion Power (10) | Never | 3 | 0 | 2 |
| Empath | Centauri Meditation (47) | Secrets of Alpha Centauri (64) | 2 | 2 | 0 |
| Thinker | Mind/Machine Interface (41) | Secrets of Alpha Centauri (64) | 0 | 1 | 3 |
| Transcend | Secrets of Alpha Centauri (64) | Never | 2 | 2 | 4 |

`population` counts all citizens. `jobs` lists the first zero to sixteen assignments in slot order. `overflow` counts additional specialists beyond the sixteen saved slots. `edited_slot` supplies the slot selected for the dialog test. A null value selects its new-job mode. Each case probes the dialog gate on the declared input assignments, before the independent energy update. This allows retired-role exceptions to be measured even when an actual UI refresh might already have replaced the role.

`minimum_size` is the minimum specialist population rule (stock value 5). `difficulty` is the human difficulty index, 0 to 5. `social_talent` supplies the signed social TALENT rating. Base slot zero belongs to faction one. The city has a headquarters, no other facilities, no units, no projects, no commerce, no energy intake or convoys, and no active riot or Golden Age. The initialized empire base count is one. The synthetic map has width and height four and a clean base tile. The fixture fixes the map-size psych scaling input at 56.

## Measurements

- `best_job` names the return value of the complete original `best_specialist` call.
- `offered_jobs` contains the stock rows that reach the dialog's row-presentation branch. Each of the seven original row decisions runs against the same table, population and selected role. The trace stops before string construction and drawing. The order follows the original table.
- `assigned_jobs` reads the saved role codes back from the two packed words after the specialist update. `specialist_income` reads the base's economy, psych and labs counters at that checkpoint. The fixture's zero starting income isolates the points contributed by all specialists, including any overflow assignments.
- The same original `base_energy` call then completes its multipliers and invokes `base_psych`. `psych_rows` captures the five successive rows of talent, drone and superdrone counts. `final_mood` reads the final counters on the base record.
- `qualifies_for_golden_age` records which destination the original upkeep routine reaches when given that recomputed base. It stops before the prior-state check, flag change, or notification.

The menu matrix covers every one of the 32 technology subsets for every role at populations four, five and six, both editing the role and requesting a new job. Other cases cover populations two and three, mood changes as workers become specialists, difficulty and TALENT, alternate minimum-size rules, the boundary between the two packed words, and overflow up to 64 specialists. A case with an unavailable saved role measures how accounting treats the supplied input without asserting that gameplay can assign it. City governor allocation, legality of every saved job set, dialog rendering and turn-level notifications remain outside this contract.

Two recorded pairs illustrate the difference between selecting a role and accounting for its income. With Fusion Power at population five, the chooser retains Technician when editing an existing Technician. A new job offers Doctor and Engineer. The energy update converts the saved Technician to Engineer and posts three economy and two labs points in both cases (`menu.1.technician.5.0` and `.1`).

With all five technologies, population four, minimum size four and social TALENT +2, an Engineer leaves two talents and one drone. A saved Doctor upgrades to Transcend and the psych step removes the drone. The subsequent original upkeep decision qualifies the second city for a Golden Age (`rule.4.engineer.2.4` and `rule.4.doctor.2.4`).

## Reproduction

Run at repository root with `PYTHONPATH=tools/behavior-tests` exported. The generator takes no arguments and writes the deterministic case file.

```sh
python3 tools/behavior-tests/generate_base_lifecycle_specialists.py
tools/behavior-tests/.venv/bin/python tools/behavior-tests/compare.py record \
  --repeat 2 --timeout 400 --cases tools/behavior-tests/cases/base-lifecycle-specialists.json \
  --command 'tools/behavior-tests/.venv/bin/python -m base_lifecycle.specialists_original --exe /path/to/terranx.exe' \
  --output /tmp/base-lifecycle-specialists-repeat2.json
```
