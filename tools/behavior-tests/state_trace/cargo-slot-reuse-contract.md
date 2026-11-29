# Replacement Transport reuses the old slot before reboarding

Both cases replay the same seeded Citizen Gaian MY2103 sea fall and the
surviving Scout's original west move to Gaia's Landing. The earlier sea
and movement checkpoints must match both frozen original reference packs.
The Scout remains independent with order 0 and raw signed transport
word 7. The removed original Transport's native slot 7 is vacant.
Gaia's Landing retains the verified Workshop Transport project 68.

The control keeps its one natural mineral. The replacement case changes
only stored minerals from 1 to 31 and verifies the readback. Both cases
take an ordinary original turn to MY2104. At the paired original
Gaian production call, the control remains at seven units and finishes
with two minerals. The replacement spends its stock before entering
vehicle creation. The create call receives the verified project, owner
and city coordinates; its paired return establishes the new slot 7,
with eight units present. The Scout remains order 0 with signed word 7
through both native production paths.

The original settled replacement case paints the production notice.
Inspecting the replacement's stack card shows CARGO: 0/2 even though
the colocated Scout has raw link 7. The player selects the Scout and
opens the original Action submenu. Clicking Sentry/Board Transport
changes the Scout to order 1, selects the replacement, and paints
CARGO: 1/2. The raw Scout field remains 7. This is one original
same-design reallocation route at a home port; other unit types and
later reads of the signed field are outside the captured route.

Each checkpoint retains all seven factions, research, cities,
treasuries, units and the projected 1,600-tile census. The paired
settled worlds match apart from the verified mineral and unit
differences. The board input changes the Scout order. The original
viewport records the production notice, focus outline, selected unit,
cargo and controls in 1024×768 top-left pixels with half-open bounds.
The native call evidence records order, positions and unit count.

## Re-record

From tools/behavior-tests, use a licensed GOG SMACX 2.0 installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/cargo-slot-reuse.json \
  --output /tmp/cargo-slot-reuse.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.cargo_slot_reuse_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/cargo-slot-reuse-private"
python -m unittest test_cargo_slot_reuse_reference
```

Original binaries, raw events and screenshots remain private.
