# Original Hive Mind Worm evaluation and attack

The pinned GOG SMACX 2.0 original runs the same first Hive AI turn with two
initial Gaian Scout Patrol damage values. With damage 6, the Hive evaluates
an adjacent attack and the Mind Worms return to The Hive. With damage 9, the
Hive evaluates the same target and then commits an attack. The Scout is
removed and the Mind Worms survive. The pair isolates two values in this first-round situation. The AI’s numerical
decision rule remains open.

## Declared inputs and checkpoints

Both cases start on the same 40×80 flat-arid fixture as the original
[first-round attack](cases/ai-rival-attack.json), using Gaians, Citizen and
original game/CRT seed 1. The seven stock factions land and found their first
bases. A private copied Hive faction source appends `UNIT, 8` to the bonuses.
The original produces the faction-owned Mind Worms alongside its ordinary
Scout Patrol. The adapter reads the original loaded designs and their weapon
and armor definitions, including the stock `Psi Attack` and `Psi Defense`
component values of −1 for Mind Worms.

After the actual Gaian Hold command, the recorder captures the `held` world.
The declared setup places the Hive worms on `(1,5)` and the held Gaian Scout
on `(2,6)`. Both are unoccupied Hive-visible land tiles in Hive territory. The
adapter stages their vehicle occupancy fields, the Scout damage and the two
directed relationship entries with bits 8 and 16 added. Original process readback
checks the changes against the whole observed state and all 56 relationship
slots. It preserves the Hive Scout at the shared originating city tile. The
prepared worlds differ only in the Scout damage value, 6 or 9.

The real `TURN COMPLETE` control gets one click at `(890,584)` in the
1024×768 original client image. `resolved` is the settled MY2102 map with the
rendered control label independently recognized. Each checkpoint gives the
seven factions, research, base slots/projects/locations, all surviving units
with owner/design/position/damage/home/order, the 56 directed relationship
slots and the two map tiles. Unit positions are original world tile indices,
with coordinates written `(x,y)`. Movement cost is in original thirds of a
move. Damage and morale are native integer values. Owner/design identities are
stable fixture aliases. Original unit slots can change after removal.

## Observed execution

The debugger launches the pinned original executable and arms execution
breakpoints after the prepared fixture reads back. It reads native arguments to
the first enemy turn, the battle evaluation/commit routine and the two combat
computations per invocation. The computation-return hook reads original
calculated offense and defense from the paired output locations validated at
entry. The native strength values retain the original integer scale. The battle code and target arguments are native values. Here option `0`
marks evaluation and option `1` marks commitment. The recorder also watches
the native unit removal and verifies the next faction's unit count. The game executes its own instructions and invokes every watched routine.

At damage 6, the Scout remains on `(2,6)` with damage 5 at the settled MY2102
checkpoint. The worms are on `(1,3)` with damage 0. At damage 9, the ordinary
Hive turn removes the Scout at damage 13 before the University begins. The
worms remain on `(1,5)` at damage 3. The underlying battle calls and settled
world are traced. Individual strikes, scoring, movement substeps, battle
animation, sounds and wild native-life behavior are outside this observation.

## Reproduction

From `tools/behavior-tests`, supply a private original install, Wine 11.20,
the configured Windows Python 3.11.9 runtime and the existing Xvfb/OCR setup.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-psi-attack.json \
  --output /tmp/ai-hive-psi-attack.json --repeat 2 --jobs 2 --timeout 480 \
  --command "python -m state_trace.ai_hive_psi_attack_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-psi-attack-private"
python -m unittest test_ai_hive_psi_attack_reference
```

Each run creates independent original processes and private fixture copies. The
repository retains the matched semantic checkpoints and events. The original
assets and private runtime artifacts stay outside the repository. The asset-free
test validates these records and rejection of malformed traces. Candidate play
is outside the contract.
