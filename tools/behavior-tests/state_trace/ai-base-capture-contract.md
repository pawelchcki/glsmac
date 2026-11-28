# Original Hive capture of University Base and University restart

The original seeded GOG Alien Crossfire 2.0 game starts from the stock
seven-player Gaians and Citizen opening on a 40×80 flat-arid map. An ordinary
Hive AI turn sends its Scout Patrol into an empty neighboring University Base.
The original city retains its native slot and tile `(12,8)`. Ownership changes
from the University to the Hive and population falls from two to one.

## Declared inputs

The human uses the ordinary Hold command. The fixture moves the original Hive
Scout from `(1,3)` to `(11,7)` and the original University Scout from the target
city to `(14,8)`. It updates the native vehicle-presence and occupant fields,
makes the invader tile and target tile known to the Hive, gives the target city
population two, and adds the two directed Commlink and Vendetta bits (24). The
population input keeps the target city in the scope of a surviving transfer.
The recorder reads each declared write back and checks for unintended changes
in the original all-player state. The other observed city fields, technologies,
balances and relationships remain as supplied by the opening before Turn Complete.

The next input is the real Turn Complete click at `(890,584)`. The debugger
arms on the exact known Hive Scout. It checks the loaded native city-transfer
call, records its entry and watches the paired return on the same stack. The
Scout has already reached `(12,8)` at entry. The original instructions decide
and resolve the outcome. The recorder issues no move or attack order.

## World and presentation

The original blocks inside the city transfer with a Security Chief notice
that the Hive eradicated the University and Zakharov escaped in a Colony Pod.
The modal snapshot shows two Colony Pods, Formers and a Scout Patrol at
`(32,62)`, and the original University capital and starting Scout are gone
from University ownership. The roster retains the reborn University slot.
The recorder takes a native snapshot while that notice is visible and measures
its caption, two report lines, illustration frame and OK button from the
original viewport. The actual OK click `(510,431)` lets the original finish
returning from the transfer. The route continues with two settled calendar
checkpoints through MY2103. The Hive still owns University Base at both. The
University has no base of its own yet and its original replacement units have
left their starting stack.

Every checkpoint retains all seven faction records, all units and bases,
research, 56 directed relationship slots, original energy credits, installed
facility IDs and the selected map tile records. The paired native transfer
entries independently read the target's owner, population, former owner,
assimilation, project, stock and facility IDs, the attacker at the tile, the
seven treasury balances and all relationships. At entry the city has Headquarters and Network Node,
5 stored minerals, and no assimilation timer. At return Headquarters is gone,
Network Node remains, minerals are 0 and the assimilation timer is 50. The
Hive treasury changes from 9 to 29 across the call, and the University
stays at 10. The breakdown of credits by cause remains open.

World coordinates use native tile indices `(x,y)`. The notice bounds are
measured pixels in the unscaled 1024×768 client with top-left origin and
exclusive right and bottom edges. The profile covers one declared exposed
last-base case with the default restart setting. The observed native rules
word has the Do or Die bit clear. Defended bases, organic capture
eligibility, other restart settings, exact per-unit removal and spawning calls,
ephemeral animations and audio are outside this trace.

## Re-record

From `tools/behavior-tests`, use an original installation, Wine 11.20, the
configured Windows Python 3.11.9 runtime and existing Xvfb/OCR setup.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-base-capture.json \
  --output /tmp/ai-base-capture.json --repeat 2 --jobs 2 --timeout 420 \
  --command "python -m state_trace.ai_base_capture_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-base-capture-private"
python -m unittest test_ai_base_capture_reference
```

Both runs use fresh original processes and private fixture copies. The tests
validate recorded semantics, native state links and geometry without game assets.
