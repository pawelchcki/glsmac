# Directed relationship flags in Alien Crossfire

This research trace exercises the original GOG Alien Crossfire 2.0
`has_treaty` and `set_treaty` helpers against authored faction data. The four
cases contain 24 ordered actions. The recorder ran every case twice using
independent fresh fixtures and accepted identical observations. The evidence
binds the executable, adapter, emulator and input fingerprints.

The fixture initializes eight target slots for each of the seven playable
factions. Each checkpoint reads back the status bits and a signed auxiliary
counter in all 56 slots, including both directions of the 21 playable pairs
and guard slots for self/native targets. The inputs supply the initial table.
Omitted cells start at zero. Each action retains all observed changes to that
table and a query also retains the full unsigned return mask. Every slot omitted
from an action's change list retained its previous value. The recorder restores
exactly the prior readback into a fresh bounded emulator for the next action.

The contact and treaty sequence first returns only the present commlink bit
from a combined request, then returns both after the treaty bit is set. At the
same checkpoint, the reverse relationship retains its independent truce bit.
In the pact/truce/vendetta case, the helper retains all five supplied
relationship bits until the explicit clear action. This establishes behavior of
the low-level helper on authored data. The higher-level diplomatic consequences
of those flags require live-game observation. Enabling raw bit `0x40` writes
`50` to the observed auxiliary counter for that direction even when the bit
is already set. Clearing the bit leaves the counter at its observed value.
The counter's gameplay meaning is outside this trace.

- [Synthetic cases](relationship-flags-cases.json)
- [Recorded observations](smacx-gog-2.0-relationship-flags.json)

Run from the repository root with the pinned reference dependencies and a
locally installed, supported executable:

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/diplomacy/relationship-flags-cases.json \
  --command 'python3 tools/behavior-tests/diplomacy_original.py --exe /path/to/terranx.exe' \
  --output /tmp/smacx-relationship-flags.json
python3 -m unittest discover -s tools/behavior-tests -p 'test_diplomacy_original.py'
```

On-map contact, proposals, treaty acceptance and breaking, dialogue, trades,
and Planetary Council actions remain open. This pack contains no live-game
presentation, campaign or multiplayer captures.
