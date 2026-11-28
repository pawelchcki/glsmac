# Original Gaia's Landing Eco Damage computation

This case observes GOG Alien Crossfire 2.0 computing Eco Damage during one
ordinary original MY2102 turn. It starts from the seeded Gaians/Citizen opening
used by the earlier ecology records. The prepared fixture changes Gaia's
Landing to population six and declares Recreation Commons, Hologram Theatre,
and Genejack Factory already installed alongside Headquarters. Six positions
in the city's 21-tile radius become rainy nutrient-bonus farms. The other
15 receive a mineral bonus and thermal borehole. The positions come from the
loaded original city radius table. The paired run adds Centauri Preserve at
the same city. Both prepared inputs are read back before either turn begins.

The original selects its own worked positions, processes production, and
calculates the city's damage. The recorder supplies no damage value,
clean-minerals history or technology ranking. It verifies four mineral
computation calls against their loaded call and return edges. Within each
call it reads the signed city damage field immediately after the original
mineral-related store. At the final worker recalculation the city works
mask 575, obtains raw mineral intake 25, and records adjusted intake
and surplus 37 in both runs. The intermediate damage changes as follows.

| Call context | Control | With Centauri Preserve |
| --- | ---: | ---: |
| Initial upkeep | 27 | 14 |
| Base recomputation | 27 | 14 |
| Later upkeep | 27 | 14 |
| Worker recalculation | 39 | 20 |

Both cases have the same observed original technology ranking and
Transcendent Thoughts count of zero. The native mineral routine returns final
Eco Damage 0 each time. The subsequent original ecology response enters and
returns with damage, clean-minerals modifier and ecology accumulator all 0.
The map census has no fungus. The original city panel independently displays
`ECO-DAMAGE: 0`.

The four checkpoints carry all seven factions, their research and treasuries,
city and unit positions, each city's installed facilities and damage, and the
native positions and flags of Gaia's Landing's radius tiles. Both variants
show eight vehicles after turn advancement, including the newly produced
Gaian unit. The settled facility maintenance increases from 6 to 8 credits
with the declared Centauri Preserve and the observed treasury goes from 9 in
the control to 7 with Preserve. The trace measures the original city title,
Eco-Damage caption, value, and Minerals caption in 1024×768 viewport
pixels. World coordinates are native tile indices.

This case isolates one installed-facility comparison for the computed
intermediate. Positive settled damage after a technology advance, additional
facilities, other worked terrain combinations and the general calculation
formula remain open.

## Re-record

From `tools/behavior-tests`, use the private original installation, Wine
11.20, Windows Python 3.11.9, and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ecology-compute.json \
  --output /tmp/ecology-compute.json --repeat 2 --jobs 2 --timeout 540 \
  --command "python -m state_trace.ecology_compute_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ecology-compute-private"
python -m unittest test_ecology_compute_reference
```

The original programs, debugger logs, frames and pilot data stay private.
