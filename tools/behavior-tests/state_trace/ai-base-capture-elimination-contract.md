# Original Hive base capture with Do or Die enabled

The original GOG Alien Crossfire 2.0 setup opens Customize Rules, enables
`Do or Die: Don't restart eliminated players`, and confirms with OK. The
recorder independently reads the checked state of all 18 visible rows.
Only the sixth row changes, and the original native rules word changes from
6670 to 6671 relative to the [restart-enabled control](ai-base-capture-contract.md).
The Do or Die checkbox, its label, and the confirmation control have measured
viewport bounds. The original receives the actual clicks at `(362,437)` and
`(679,738)`. The recorder makes no rule-memory write.

## Paired capture

The two routes use the same loaded map, Gaians, Citizen difficulty, PRNG seed,
Hold action and adjacent base fixture. The declared fixture placements,
visibility, city population and initial war flags are the same as the
restart-enabled capture. The all-player worlds through the entry to the
original transfer match after accounting for the rule bit and captured setup
control. The initial Hive enemy-turn and transfer-entry events match exactly.
The original Hive Scout enters the empty University Base at `(12,8)` and
transfers the city to the Hive in both routes.

With Do or Die enabled, native faction slot 3 becomes inactive. The original
University Scout disappears and no new University units appear at `(32,62)`
or elsewhere by MY2103. The transfer return has an alive mask of 247 and six
units. The restart-enabled return has an alive mask of 255 and ten units,
including four new University units. The no-restart route skips University
on both subsequent observed rival rounds. All seven original faction slots,
including the inactive University record, remain in the census.

The Security Chief notice says Zakharov has been captured and interrogated
in the Do or Die route. The caption, illustration frame, and OK bounds match
the prior restart notice. The two body lines have separately measured glyph
bounds. A real OK click allows the original capture function to return, after
which all living rivals progress through the two observed calendar turns.

## Native and painted scope

Every checkpoint retains all original cities and units, faction liveness,
research, treasuries, installed facilities and 56 directed relationships. The
captured city retains its slot, Hive ownership, remaining Network Node and
assimilation state in both routes. The observed faction treasuries and living
factions' units and cities agree through MY2103. Differences by MY2102 include
the dormant University's owned technologies and four directed flags involving
it. The MY2103 Spartan and Believer research target IDs also differ across this
pair. The trace preserves those observed differences, with no attribution to
an individual RNG call or decision branch.

The original rules and notice measurements are pixel bounds in a 1024×768
client, with top-left origin and exclusive right and bottom edges. Native
locations are world tile indices. This is one exposed last-base transfer with
two observed rules settings. Defended bases, negotiated surrender, exact
removal/spawn instructions, audio, and outcomes past MY2103 remain open.

## Re-record

From `tools/behavior-tests`, supply an original installation, Wine 11.20,
the Windows Python 3.11.9 path and the existing Xvfb/OCR setup.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-base-capture-elimination.json \
  --output /tmp/ai-base-capture-elimination.json --repeat 2 --jobs 2 --timeout 420 \
  --command "python -m state_trace.ai_base_capture_elimination_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-base-capture-elimination-private"
python -m unittest test_ai_base_capture_elimination_reference
```

The deferred asset-free tests verify the rule, phase, paint, world and native
trace links. Raw screenshots remain private.
