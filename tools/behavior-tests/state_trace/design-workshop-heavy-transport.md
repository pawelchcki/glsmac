# Original Heavy Transport eligibility and cargo capacity

The three cases use the pinned GOG Alien Crossfire 2.0 executable and the actual 1024×768 original viewport. They start a Citizen Gaian game with seed 1 on a 40×80 arid map with coastal shallows. The private Gaian text adds Doctrine: Flexibility (`DocFlex`) and Nanometallurgy (`Metal`) to the installed Ecology setup. The hashes of the original text, fixture text, and map are recorded. Each case is captured in two independently launched original sessions.

## Installed availability

The first case uses the pinned installed `alphax.txt` and its Heavy Transport prerequisite `Disable`. The ordinary Transport Foil's Special Ability picker offers No Special Ability, Deep Pressure Hull, Carrier Deck, and Repair Bay. Cancel and reopen preserve those four available choices, the selected option, the same draft, and the native roster. Heavy Transport is absent through that lifecycle.

## Private enabled-rules comparison

The other two cases both load the same private copy of `alphax.txt`. The fixture changes only the Heavy Transport row's prerequisite from `Disable` to `Metal` and preserves the field alignment with padding. The original data hash is `bb01e3ac23793da0a46713f4851d65e63b599c24aef8300ffe45e7e57b332c42`. The private enabled data hash is `44247b15595c70c0d12b664aad4f9cc38d4f9d5420606f704e68f43993d8d5ca`. Ability flags, other component rules, and the executable used in both branches retain their original values.

The added picker option paints `HEAVY TRANSPORT: +50% TRANSPORT CAPACITY`. Three Down presses and Return select it. The player applies the original Heavy Transport name in native slot 127 with ability bit 524288. Its Foil chassis, Transport equipment, armor, and fission reactor match the stock slot 3 recipe `(3,19,0,1)`. The cost quote increases from 24 to 32 minerals. Both gameplay branches author the same design so the only unit choice difference is which design the player places through the original Scenario Editor.

The opening Scout is held away from the test inputs. The editor creates a ship as runtime unit 7 and three equal Green Scout Patrols as 8, 9, and 10, all homed to base 0 at Gaia's Landing `(19,67)`. The editor is switched off before the observed gameplay actions. Actual Tab activates the ship and Scouts. The first Scout uses the original Action menu's enabled Sentry/Board Transport command. After the root menu closes, the next two Scouts use its painted `L` shortcut. The first command sets Sentry while the carrier word stays −1. The next command attaches Scouts 8 and 9 to ship 7 in both branches.

| After actual controls | Stock Transport Foil | Heavy Transport |
| --- | --- | --- |
| Empty, selected ship | `CARGO: 0/2` | `CARGO: 0/3` |
| After second Sentry/Board action | `CARGO: 2/2` | `CARGO: 2/3` |
| After third Sentry/Board action | `CARGO: 2/2`, Scout 10 stays unlinked in Sentry | `CARGO: 3/3`, Scout 10 links to ship 7 |
| After one northeast move to `(20,66)` | Ship and Scouts 8 and 9 enter the shallows, Scout 10 remains at the dock | Ship and all three linked Scouts enter the shallows |

Native observations include every player, unit and base, both terrain tiles, the camera and active selection, city minerals, treasuries, movement, orders, and the verified carrier word of each human unit. Original viewport rectangles include the Workshop layouts and ability picker, editor warning and unit picker, actual Action menu rows and Sentry/Board shortcut, selected stack card, tile and unit panels, and cargo values. Locations are top-left viewport coordinates with exclusive right and bottom bounds. Tile panel coordinates are the actual painted values. The native actor positions are sampled independently of the tile panel.

Reproduce with `compare.py record`, `state_trace/cases/design-workshop-heavy-transport.json`, the `state_trace/workshop_heavy_transport_original.py` adapter, `--repeat 2 --jobs 1`, and `--timeout 600`. The published observation is `state_trace/observations/smacx-gog-2.0-design-workshop-heavy-transport.json`. Original game files, screenshots, and logs remain private.
