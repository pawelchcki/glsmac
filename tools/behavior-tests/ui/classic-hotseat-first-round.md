# Classic Hotseat setup and first local round

Two fresh classic `terran.exe` runs under Wine 11.20 match 26 checkpoints,
including the previously recorded main menu. This case uses the local
Hotseat route, a randomly generated Standard Planet, Citizen difficulty,
and standard rules.
[Main menu](classic-menu-locations.md),
[case](cases/classic-hotseat-first-round.json),
[original evidence](observations/smac-gog-classic-hotseat-first-round.json).

Multiplayer Setup opens with Internet TCP/IP selected. Choosing
**Hotseat/Play-by-Email** changes the highlighted transport. **OK**
opens the Hotseat menu with New Multiplayer Game, Multiplayer Scenario,
and Load Multiplayer Game. The trace chooses New Multiplayer Game and
keeps the original defaults for map type, planet size, difficulty, and rules.

The first faction is Gaia's Stepdaughters with the default leader name
Deirdre. **Yes** and **OK** reopen the faction chooser for the second
human. Attempting to choose the Gaians a second time raises the
duplicate-faction message. Dismissing it restores the seven-faction
chooser. Choosing Human Hive with the default name Yang produces a list
of both human participants. **OK** starts the local game with **No** still
selected for adding another player.

| Original control or panel | Measured viewport bounds |
| --- | --- |
| Multiplayer Setup window | [261, 284, 763, 484] |
| Hotseat/Play-by-Email transport | [271, 424, 751, 440] |
| Add-player dialog, one seat | [187, 268, 836, 500] |
| Add-player dialog, two seats | [187, 258, 836, 510] |
| Duplicate warning | [186, 333, 838, 435] |
| Handoff caption and form frame | [175, 259, 849, 468] |
| Handoff empty password entry | [405, 441, 841, 460] |
| Handoff Save and Exit / OK | [181, 474, 508, 494] / [514, 474, 841, 494] |
| Hold order glyph / end-turn prompt | [15, 712, 39, 721] / [372, 528, 643, 537] |

The **Next Player Turn** handoffs identify Deirdre at MY2101, Yang at
MY2101, then Deirdre at MY2102. Each hides the world viewport and campaign
values and offers the empty password entry, Save and Exit, and OK.
After the Gaian guide closes, both human maps show a Scout Patrol with
one move and No Orders. Pressing **H** changes the visible order to Hold,
keeps MY2101, and shows the prompt to end the turn. The separate **Enter**
input produces the next covered handoff.

The evidence measures menus, roster options, identity forms, participant
and warning dialogs, all handoff controls, the tutorial buttons, and
scoped active HUD elements. Bounds use the unscaled 1024×768 viewport
with a top-left origin and exclusive right and bottom edges. Private
readbacks preserve the random terrain panel, minimap geometry, and
energy reserves for each run. Both seats retain their exact visible
tile panel and reserves across Hold. Dynamic message contents, animation
timing, hidden faction state, password entry or save effects, and network
and email routes remain outside this classic paint-only case.
[Recorder](classic_hotseat_first_round_original.py),
[evidence tests](../test_classic_hotseat_first_round.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-hotseat-first-round.json \
  --command 'python3 tools/behavior-tests/ui/classic_hotseat_first_round_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-hotseat-raw' \
  --output /tmp/smac-classic-hotseat.json --timeout 460 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_hotseat_first_round.py
```
