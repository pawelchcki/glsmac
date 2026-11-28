# Original Probe Team drain of Hive energy reserves

The original Drain Energy Reserves mission transfers five energy from the
Hive to the Gaians. The Operations Director reports the amount. The original
then removes the Probe Team and keeps the transfer. Two fresh GOG Alien
Crossfire 2.0 runs under Wine 11.20 match at five checkpoints.
[Case](cases/probe-drain-energy.json),
[original observations](observations/smacx-gog-2.0-probe-drain-energy.json).

## Original encounter and reply

The recorder replays the original Gaians/Citizen opening, including the
private `UNIT, 6` faction input, original movement out of the first-city
stack, and standalone placement at `(1, 5)` south of The Hive. The first
five states match the frozen infiltration encounter through its original
mission menu. The world remains in MY 2101. [Infiltration trace](probe-infiltration.md).

The visible menu initially highlights Infiltrate Datalinks. Clicking
`(400, 423)` selects the fourth of the six rows, Drain Energy Reserves.
Its painted bounds are `[183, 414, 838, 434]`. The selection leaves the
native mission byte and energy counters unchanged. Return executes mission
ID 3 and displays the drained amount. Paint is measured in a 1024×768
viewport with top-left origin and exclusive right and bottom edges.

| Original phase | Gaian energy | Hive energy | Probe Team |
| --- | ---: | ---: | --- |
| Mission menu and row selected | 11 | 10 | Slot 1 at (1, 5) |
| Transfer report | 16 | 5 | Slot 1 with native mission ID 3 |
| Mission success and team loss | 16 | 5 | Removed |
| Map | 16 | 5 | Removed, Scout selected |

Four original hardware events record the Probe entry against base slot 1,
the Hive debit, the Gaian credit, and removal of the same team. The visible
report and the two native reserves agree on five energy. There is no observed
payment in either reserve. The report acknowledgment and the later loss
notice each use the measured OK control `[182, 422, 840, 442]`.
[Recorder](probe_drain_energy_original.py), [hardware observer](probe_drain_energy_win.py).

Both directed relationship words stay clear. All seven factions, the seven
bases, and every surviving vehicle are accounted for. Technology ownership,
the five other energy balances and the other observed relationship fields
stay stable. The raw state flags of all seven bases stay stable, including
The Hive’s word at zero.
The original slot 1 belongs to the Hive Scout after roster compaction.
Screenshots and runtime files remain private. [Evidence tests](../test_probe_drain_energy_reference.py).

The case covers one successful drain and its observed team loss. Repeat
missions against a previously drained base and other outcomes remain open.

## Re-record

Use the original capture dependencies and set `SMAC_UI_WINDOWS_PYTHON_ROOT`
to the Windows helper directory. [Capture dependencies](ai-opening-contract.md#capture).

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/probe-drain-energy.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/probe_drain_energy_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-probe-drain-energy-raw' \
  --output /tmp/smac-probe-drain-energy.json --timeout 270 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_probe_drain_energy_reference.py
```
