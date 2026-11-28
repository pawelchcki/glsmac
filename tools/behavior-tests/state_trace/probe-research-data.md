# Original Probe Team procurement of Hive research data

In the original Procure Research Data mission, the Gaians extract Doctrine:
Loyalty from The Hive. Acknowledging the extraction report adds that
technology to the Gaian roster and opens a separate acquisition notice. The
Hive keeps its technology. Acknowledging acquisition removes the Probe Team,
and the original displays a mission-success and team-loss report. Two fresh
GOG Alien Crossfire 2.0 runs under Wine 11.20 match at six checkpoints.
[Case](cases/probe-research-data.json),
[original observations](observations/smacx-gog-2.0-probe-research-data.json).

## Original input and painted controls

The recorder first matches the frozen Gaian/Citizen infiltration prefix
through the original six-row menu. That case uses the private `UNIT, 6` Gaian
starting input, ordinary original movement out of the base stack and declared
standalone placement at `(1, 5)` before moving toward The Hive at `(1, 3)`.
[Infiltration trace](probe-infiltration.md).

Clicking `(400, 379)` highlights the second row, Procure Research Data, at
`[183, 370, 838, 390]`. Return runs mission ID 1. The original Operations
Director reports the extraction of Hive files on Doctrine: Loyalty. Its
painted OK control is `[182, 422, 840, 442]`. The next Return acknowledges
extraction and opens the separate technology notice. Its painted OK control
is `[252, 649, 772, 669]`. Another Return opens the team-loss report, whose
OK control is `[182, 422, 840, 442]`. A final Return resumes the map with the
Gaian Scout selected. These bounds use a 1024×768 viewport with top-left
origin and exclusive right and bottom edges.

| Original checkpoint | Gaians own tech 43 | Hive owns tech 43 | Probe Team |
| --- | --- | --- | --- |
| Mission menu and selection | No | Yes | Slot 1 at (1, 5) |
| Operations Director extraction report | No | Yes | Slot 1 with mission ID 1 |
| Technology acquisition notice | Yes | Yes | Slot 1 with mission ID 1 |
| Mission-success and team-loss report | Yes | Yes | Removed |
| Map | Yes | Yes | Removed, Scout selected |

## Native observation

The trace watches the original Probe entry, the technology acquisition
entry, the Doctrine: Loyalty owner-byte write, and removal of the same
Probe Team. The owner byte changes from `0x04` to `0x06`.
The Hive’s research-theft counter for the Gaians increments from zero to
one by the extraction report. The Hive’s base state gains flag `0x40`
when acquisition is acknowledged and the team-loss report opens.
The other recorded counter slots and base state flags stay stable.

All seven factions, seven bases, and the original vehicle roster are
accounted for. The case remains in MY 2101. Research progress and targets
stay stable, as do the energy reserves and recorded relationship rows.
Both directed Gaian–Hive status words stay clear. Screenshots and runtime
files remain private.
[Recorder](probe_research_data_original.py), [hardware observer](probe_research_data_win.py),
[evidence tests](../test_probe_research_data_reference.py).

The scope is one successful research procurement and the observed loss of
its team. Repeat attempts against the same base, an unavailable mission,
agent escape, alternative technology choices, and subsequent turn effects
remain open.

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and load
the capture dependencies. [Capture dependencies](ai-opening-contract.md#capture).

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/probe-research-data.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/probe_research_data_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-probe-research-data-raw' \
  --output /tmp/smac-probe-research-data.json --timeout 270 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_probe_research_data_reference.py
```
