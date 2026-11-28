# Original Design Workshop trace

This scenario starts a fresh Gaian game at Citizen difficulty under standard
rules on the same synthetic flat, arid 40 × 80 map as the
[seeded opening trace](../state_trace/reference-profile-contract.md).
It supplies seed 1 before confirming the leader. The recorder reads the live
game throughout and uses ordinary key and pointer input.

| Checkpoint | Observation on the declared inputs |
| --- | --- |
| U opens the Workshop | New draft in the first faction slot, numbered 64 internally. Scout Infantry preview costs 8 minerals. |
| Click stock Formers | Slot 1 has Terraforming Unit equipped. The preview costs 16 minerals. |
| Click Weapon | The modal scalar rises from 1 to 2. Three cells carry visible labels in the weapon grid. The draft is unchanged. |
| Click Hand Weapons | The scalar returns to 1. The weapon changes to ID 0. The preview shows a new Scout Infantry draft based on the old design. |
| Click Apply | The Workshop selects stock slot 2, Scout Patrol. The active prototype inventory is unchanged. |
| Click Cancel, press U, press Escape | Cancel returns to the map. Reopening restores the original first-slot draft. Escape returns to the map again. |

The [input](cases/design-workshop.json) and [recording](observations/smacx-gog-2.0-design-workshop.json)
cover those eight controls and the initial map, for nine observations per run.
At each point the observer checks that the captured seven-faction roster, bases,
units, and research fields are unchanged. It reads all 512 prototype slots
and reports changes to active prototypes against the initial inventory.
Each checkpoint requires two stable semantic reads and actual rendered evidence
for the Workshop caption, status, quoted cost and preview name, or the
positions of visibly labelled picker cells. Pixel captures and original binaries
stay outside the repository.

Coverage includes this stock-to-draft and duplicate-Apply path at 1024 × 768.
A separate [creation trace](design-workshop-creation.md) covers a distinct
Laser Squad under a starting-technology override. Renaming, retirement,
obsolescence, upgrading, other components, broader tech levels, sound and
preview animation remain open. The recording measures original behavior only.

## Re-record

Use the optional Wine/Xvfb, Windows Python helper and original assets from
the [reference profile](../state_trace/reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory. The host
Python environment needs Pillow and can read English Tesseract data.

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop.json \
  --command 'python3 tools/behavior-tests/ui/workshop_trace_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-raw' \
  --output /tmp/smac-workshop-observations.json --timeout 220
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_trace.py'
```

The recorder binds the executable, installed assets, synthetic map, observer,
Wine and English OCR model to two independent agreeing executions. The Python
test validates the checked-in input binding and transitions without the original
installation.
