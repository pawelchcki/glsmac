# Original Hive AI Scout Patrol attack

The Hive AI attacks a Gaian Scout Patrol during its ordinary MY 2101 turn. It
considers the adjacent target, enters the original battle execution path, and
loses its own Scout Patrol. The Gaian defender stays at `(2, 6)` with native
damage 9 and earns Green morale. Six checkpoints match in two fresh GOG Alien
Crossfire 2.0 runs under Wine 11.20. [Case](cases/ai-rival-attack.json),
[original observations](observations/smacx-gog-2.0-ai-rival-attack.json).

## Prepared encounter

The case starts from the original 40×80 flat-arid seed 1 map as Gaians on
Citizen. After an ordinary Hold input for the human Scout, a declared input
relocates the Hive Scout to `(1, 5)` and the Gaian Scout to `(2, 6)`, outside
any base. Both tiles are Hive territory and visible to the Hive before
placement. The fixture stages 6 native damage on the Gaian defender and adds
Commlink and Vendetta bits (`24`) in both directions. It verifies all seven
starting factions, the occupancy records, all 56 directed relationship
fields, and the scope of the changes against the native state. The
human's next gameplay input is Turn Complete. It issues no attack command.

## Ordered original events

| Entry | Native observations |
| --- | --- |
| Hive enemy turn | Active faction 2, seven vehicles and seven bases |
| Battle evaluation | Hive Scout slot 1 aims at `(2, 6)`, option 0 and unit order 24 |
| Two combat computations | Both use Hive slot 1 and Gaian slot 0 at the staged tiles |
| Battle execution | Same target, option 1 and attacker order 88 |
| Two combat computations | Both still use the same Scout pair |
| Vehicle removal | Hive slot 1, damage 10. Its record's coordinates are already `(-2, -2)` at this entry |
| University enemy turn | Six vehicles and seven bases remain |

The 14-event hardware sequence also includes slots 4 through 7 and native
slot 0 on MY 2102. It captures four named execution entries and their relevant
arguments or unit records. The original code executes each event normally.
The settled world accounts for all seven factions, seven starting bases,
and the six surviving vehicles. After the Hive Scout is gone, slot 1 belongs
to the University Scout. The Gaian survivor's damage changes from 6 to 9 and
native morale from 1 to 2. [Recorder](ai_rival_attack_original.py),
[hardware observer](ai_rival_attack_win.py).

The original Security Chief notice shows the defender reaching Green status.
At that checkpoint both native unit records are still present. Confirming
OK lets the original finish removal and open the First Planetary Battle
milestone. The milestone names Deirdre as the winner and Yang as the opponent.
Back opens the gallery, and Close returns to the map at MY 2102. The trace
measures the three confirmation controls and the promotion and milestone
labels in a 1024×768 viewport. [Evidence tests](../test_ai_rival_attack_reference.py).

This trace covers one conventional ground attack on a staged injured Scout.
A single private full-health pilot used the same positions and relationship
bits. It reached MY 2102 with both Scouts undamaged and on their original
staged tiles. That control is diagnostic. Broader AI decision criteria,
attack odds, individual damage rounds, base assaults and other opponents
remain outside the repeat-backed case.

## Re-record

Use the original capture dependencies and set `SMAC_UI_WINDOWS_PYTHON_ROOT`
to the Windows helper directory. [Capture dependencies](ai-opening-contract.md#capture).

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-rival-attack.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/ai_rival_attack_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-ai-rival-attack-raw' \
  --output /tmp/smac-ai-rival-attack.json --timeout 270 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_ai_rival_attack_reference.py
```
