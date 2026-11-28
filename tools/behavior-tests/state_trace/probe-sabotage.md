# Original Probe Team sabotage denied at Hive headquarters

The original lets the Gaian Probe Team choose targeted sabotage against
the Hive’s Scout Patrol production. The Operations Director then identifies
the headquarters’ high security and offers Abort or Proceed. The proceed
row displays `0%, -50%`. Confirming it produces the original compromised
team report. Acknowledging that report removes the Probe Team. The Hive
keeps the Scout Patrol project and its five minerals. Two fresh GOG Alien
Crossfire 2.0 runs under Wine 11.20 match at ten checkpoints.
[Case](cases/probe-sabotage.json),
[original observations](observations/smacx-gog-2.0-probe-sabotage.json).

## Original input and measured locations

The recorder matches the frozen Gaian/Citizen opening through the original
mission menu. It uses the declared Probe Team starting bonus and the
same standalone placement at `(1, 5)` near The Hive at `(1, 3)`.
The mission stays in MY 2101. [Infiltration trace](probe-infiltration.md).

| Original choice or control | Painted viewport bounds | Observed input |
| --- | --- | --- |
| Activate Sabotage Virus | [183, 392, 838, 412] | Click (400, 401), then Return |
| Widespread option, 100%, 50% | [183, 420, 838, 440] | Initial scope selection |
| Specific target, 50%, 0% | [183, 442, 838, 462] | Click (410, 451), then Return |
| Perimeter Defense | [182, 340, 839, 360] | Initial target selection |
| Scout Patrol (Production) | [182, 362, 839, 382] | Click (420, 372), then Return |
| Attempt to abort mission | [182, 384, 839, 404] | Other visible target-menu option |
| Abort mission | [183, 420, 838, 440] | Initial security-warning selection |
| Proceed to viral activation, 0%, -50% | [183, 442, 838, 462] | Click (430, 451), then Return |
| Compromised report OK | [182, 422, 840, 442] | Return to acknowledge |

The projection records every visible choice and acknowledgment control in
the exercised dialogs, selected rows, caption and message frames, text
glyph locations, illustration paint where present, and the warning’s
negative-sign glyph. The 1024×768 viewport uses a top-left origin with
exclusive right and bottom bounds.

## Native outcome

The Probe action progresses from 0 in the opening menu to 2 at the scope
chooser and 10 at the target chooser. The team remains at `(1, 5)` while
the compromised report is visible. Acknowledging the report removes it
and restores the map with the Gaian Scout selected. The hardware trace
records the original Probe entry and vehicle removal. Neither watched
Hive mineral field receives a write between arming and the outcome.

The seven-faction guard accounts for every unit and base, production and
mineral stocks, installed facility bits, research, energy, and the
observed relationship rows. Both directed Gaian–Hive status words stay
clear. Screenshots remain private.
[Recorder](probe_sabotage_original.py), [hardware observer](probe_sabotage_win.py),
[evidence tests](../test_probe_sabotage_reference.py).

This case covers the forced headquarters attack and the observed denial.
Other targets, successful sabotage, the abort choices, widespread
sabotage, and its later turn effects remain open.

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and load
the original capture dependencies.
[Capture dependencies](ai-opening-contract.md#capture).

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/probe-sabotage.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/probe_sabotage_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-probe-sabotage-raw' \
  --output /tmp/smac-probe-sabotage.json --timeout 275 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_probe_sabotage_reference.py
```
