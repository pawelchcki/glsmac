# Original positive Eco Damage after a technology grant

In the seeded GOG Alien Crossfire 2.0 Gaians/Citizen opening, the original
Scenario Editor opens the Gaian Edit Technologies inventory. The user selects
Advanced Subatomic Theory, reads its Distant status, and clicks Toggle. The
original named breakthrough appears. After acknowledgment, the same row
reads Discovered. The Gaian owned technology list changes from `[6]` to
`[6,12]`. The native ranking reads 0 before Toggle, 2 with the breakthrough
open, and 4 when the inventory returns. The six rival ownership and ranking
projections agree throughout.

The Scenario Editor closes before preparation and ordinary play resumes. The
original retains its editor-use marker. The only native fixture writes apply
the already [recorded worked-city preparation](ecology-compute-contract.md)
to Gaia's Landing. These populate the city, add the common facilities, and
set the declared terrain around the city. The original technology grant
supplies the ownership and ranking changes through its actual interface.
The recorder observes the original damage and ecology counters by reading
their native fields.

One ordinary Hold and Turn Complete advances to MY2102. All 14 native events
match the earlier control's mineral context and chronology, including final
raw mineral intake 25, adjusted intake 37, worked mask 575, and intermediate
damage 39. With the granted technology, each of the four original mineral
calls returns final damage 1. The original ecology response receives 1 and
leaves it unchanged while increasing the Gaian ecology accumulator from 0
to 1. The native clean-minerals modifier stays zero. No fungus or native
spawn appears in the observed world. The other settled differences from
the control are the Gaian ownership list and the recorded editor context.

The city panel independently displays its red `Eco-Damage: 1` readout and
mineral intake/consumption `037 - 000`. The eight checkpoints keep all seven
factions, city and unit positions, and the 21 radius tiles. Original viewport
pixels anchor the selected technology row and status, named breakthrough,
acknowledgment and city readouts. World positions are native tile indices.
Further turns, research under ordinary labs, and the general damage formula
are outside this bounded case.

## Re-record

From `tools/behavior-tests`, use the original installation, Wine 11.20,
Windows Python 3.11.9 and the existing Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ecology-positive.json \
  --output /tmp/ecology-positive.json --repeat 2 --jobs 2 --timeout 420 \
  --command "python -m state_trace.ecology_positive_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ecology-positive-private"
python -m unittest test_ecology_positive_reference
```

The actual game, raw frames and debugger logs remain private.
