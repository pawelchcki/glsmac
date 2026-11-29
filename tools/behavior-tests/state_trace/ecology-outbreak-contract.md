# Original wildlife birth after the Gaia's Landing bloom

Two GOG Alien Crossfire 2.0 routes repeat the original
[Gaia's Landing bloom](ecology-bloom-contract.md) on the same stock
Gaians/Citizen 40×80 seeded map. At the original first-city ecology entry in
MY2102, both cases declare damage 200 and the same visibility bit at `(20,62)`.
They stage the native clean-minerals modifier as 5 or 6. The recorder checks
the data readback before the original upkeep resumes. No unit or fungus bit
is written by the fixture. This tests the original response under two declared
histories, without requiring that the preceding fungal blooms occurred in the
observed campaign.

Both routes bloom at `(20,62)`, increment their clean-minerals modifier by one
and record the same native ecology accumulator of 266. The original case with
input 5 reaches 6 and completes the turn with the original seven units. The
case with input 6 reaches 7 and makes two actual native creation calls after
the observed warning and two interludes. The returned units have neutral
owner slot 0, no damage and native morale 1 at creation.

| Original creation order | Design | Native unit slot | Tile |
| --- | --- | --- | --- |
| First | Fungal Tower (19) | 7 | (20,62) |
| Second | Mind Worms (8) | 8 | (20,62) |

The paired entry and return watches verify the loaded call edges, stack,
original creation arguments and actual allocated unit records. The independent
settled world retains both units. At return the target has fungus and an
occupied-tile flag. Its visibility mask includes both the declared Gaian bit
and the neutral bit. The 1,600-cell census independently records the same
neutral visibility bit appearing on eight surrounding tiles. The original
human and six rival factions, their research, bases, facilities, treasuries
and forces remain in every checkpoint. Both cases agree on the other observed
world fields.

## Visible route and limits

Both routes show the Operations Director fungus warning followed by a Book of
Planet interlude. The positive route shows a second cover and story before the
first native unit creation. The trace measures the warning's caption, glyph
line, artwork frame and OK button, each cover's displayed text and OK button,
and bounded text regions for both stories. The settled map identifies
Xenofungus and `(20,62)` in the tile HUD. The scope uses unscaled 1024×768
viewport pixels with top-left origin and exclusive right and bottom edges.
World placement uses native tile indices. The settled frame leaves the new
neutral units outside the measured paint scope.

The two inputs isolate this one native outcome. General spawn thresholds,
the selection of species and sites, full animation and audio capture, natural
historical accumulation, and later wildlife movement remain open.

## Re-record

Use the private original installation, Wine 11.20, Xvfb/OCR and configured
Windows Python 3.11.9 runtime, from `tools/behavior-tests`.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ecology-outbreak.json \
  --output /tmp/ecology-outbreak.json --repeat 2 --jobs 2 --timeout 540 \
  --command "python -m state_trace.ecology_outbreak_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ecology-outbreak-private"
python -m unittest test_ecology_outbreak_reference
```

The asset-free tests verify the paired ecology, world, unit and painted-view
observations. The original executable and raw frames stay private.
