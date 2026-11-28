# Original two-human Hotseat round

The [case](cases/hotseat-first-round.json) enters New Multiplayer Game through
the original Hotseat service, loads a supplied flat-arid 40 × 80 map, and
chooses Citizen and standard rules. It adds a Gaian human seat, attempts to
reuse the Gaian faction, then adds a Hive seat after the original duplicate
warning. Seed 1 is applied immediately before completing the roster.

The [original record](observations/smacx-gog-2.0-hotseat-first-round.json)
contains eleven checkpoints from two independent agreeing Wine 11.20 runs.
Each of the seven in-world checkpoints records all seven factions, bases and
units. Unit and base map locations use native staggered tile coordinates.
Each handoff records the displayed next player and year, active native
faction, and whether sampled pixels across the upper viewport are black.

| Handoff | Observed mission year | Active faction | Gaian and Hive Scout orders |
| --- | --- | --- | --- |
| Initial | 2101 | Gaians | 0, 0 |
| After the Gaian player Holds and completes the turn | 2101 | Hive | 2, 0 |
| After the Hive player Holds and completes the turn | 2102 | Gaians | 2, 2 |

The original rejects the second Gaian seat and accepts the distinct Hive
seat. The game starts with humans in native faction slots 1 and 2 and five
opponents. The upper viewport samples are black at all three handoffs.
Accepting the initial handoff opens the named faction's map and selects its
Scout. The scenario covers an empty password field with Enter. Save and Exit,
password assignment and verification, email delivery, additional seats,
and network transport remain open.

## Re-record

Use the supported game installation and
[reference-profile dependencies](reference-profile-contract.md). Set
`SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows Python helper directory.

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/hotseat-first-round.json \
  --command 'python3 tools/behavior-tests/state_trace/hotseat_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-hotseat-raw' \
  --output /tmp/smac-hotseat-first-round.json --timeout 270
python3 -m unittest discover -s tools/behavior-tests -p 'test_hotseat_first_round_reference.py'
```
