# Original Probe Team infiltration of The Hive

The original Gaian Probe Team infiltrates The Hive and opens Yang's intelligence
report. Closing the report produces an Operations Director notice confirming
mission success and the team's loss. The original removes the Probe Team, keeps
the infiltration flag, and returns to the same mission year. Two fresh GOG
Alien Crossfire 2.0 runs under Wine 11.20 match at eight checkpoints.
[Case](cases/probe-infiltration.json),
[original observations](observations/smacx-gog-2.0-probe-infiltration.json).

## Declared approach

The original Gaians/Citizen game starts on the seeded 40×80 flat-arid map.
A private Gaian faction input adds the supported `UNIT, 6` bonus, which places
one stock Probe Team alongside the original Scout. It starts at Gaia's Landing
`(19, 67)` in vehicle slot 1, with native home `−1`. Tab selects it; an ordinary
`KP_Right` move goes to `(21, 67)`, clears its stack, and spends three movement
thirds. The fixture relocates the standalone team and linked occupancy to
`(1, 5)`, an empty land tile south of The Hive `(1, 3)`. The relocation leaves
terrain visibility and the two directed relationship words as originally read.
One ordinary `KP_Up` input toward the foreign base opens the mission menu.

The Operations Director shows six visible missions. Infiltrate Datalinks is
selected initially. The other observed rows are Procure Research Data,
Activate Sabotage Virus, Drain Energy Reserves, Incite Drone Riots and
Assassinate Prominent Researchers. The menu measures each painted row and the
OK and Cancel controls. The first row occupies `[183, 348, 838, 368]` and
the remaining rows start 22 pixels apart. The observed controls occupy
`[184, 488, 508, 508]` and `[514, 488, 838, 508]`. All bounds use the original
1024×768 viewport with top-left origin and exclusive right and bottom edges.

## Observed mission result

| Checkpoint | Native Gaian → Hive status | Probe Team | Original display |
| --- | --- | --- | --- |
| Mission menu | `0` | Slot 1 at (1, 5) | Infiltrate Datalinks selected |
| Confirm with Return | `0x1000` | Slot 1 at (1, 5) | Gaian Intelligence Files for Yang |
| Close report | `0x1000` | Removed | Mission success and team loss |
| Acknowledge | `0x1000` | Removed | Map with the Gaian Scout selected |

The reverse Hive → Gaian status stays clear. The report shows The Hive as
headquarters, 10 Hive energy, and Doctrine: Loyalty in its technology list.
The recorded Datalinks and Close controls occupy `[265, 510, 511, 530]` and
`[513, 510, 759, 530]`. The Gaian energy stays at 11, and the energy reserves
of all seven factions are unchanged. No technology changes ownership. The
original removes only the Probe Team. The Hive Scout moves into native slot 1
when the roster compacts. All seven factions and bases, each surviving unit,
and the other directed relationship fields are checked. The game stays in
MY 2101.

Four hardware events record the original Probe entry against base slot 1,
the directional infiltration write, the intelligence report for faction 2,
and the original Probe Team removal in that order. The reference preserves normalized original
observations and keeps screenshots and modified faction inputs private.
[Recorder](probe_infiltration_original.py), [hardware observer](probe_infiltration_win.py),
[evidence tests](../test_probe_infiltration_reference.py).

This case covers a first infiltration with one input-granted team and one
observed loss outcome. The Cancel action, other missions, alternate odds and
longer-term infiltration effects remain outside this case.

## Re-record

Use the original capture dependencies and set `SMAC_UI_WINDOWS_PYTHON_ROOT`
to the Windows helper directory. [Capture dependencies](ai-opening-contract.md#capture).

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/probe-infiltration.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/probe_infiltration_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-probe-infiltration-raw' \
  --output /tmp/smac-probe-infiltration.json --timeout 270 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_probe_infiltration_reference.py
```
