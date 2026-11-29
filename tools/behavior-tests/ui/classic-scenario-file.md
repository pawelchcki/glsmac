# Classic original scenario file Save and Load

The pinned classic original opens its own Save Scenario and Load Scenario
selectors. The trace measures their frame, directory and file rows, selection,
filename field, original marks and both footer controls in half-open
1024×768 viewport pixels. The default generated filename keeps its measured
selection and glyph bounds. The recorder verifies the entered private name.

The original editor enables the technology objective flag and sets the victory
objective count to 234. Canceling Save leaves the private scenario file absent.
Confirming Save writes a real classic scenario file with format version 86.
The live flag and count are then reset. Canceling Load preserves those live
values. Confirming Load restores the saved flag and 234, as independently read
from both original editor dialogs. The selected Scout and MY2101 remain visible.
The confirmed load preserves Map and Information on the editor toolbar. The
Terrain side control is absent in that captured state. Both Load routes
preserve the actual file contents.

Two fresh original runs match across 47 checkpoints. Generated worlds produce
different private file lengths and data. The published evidence records the
format and validated UI results. Each capture keeps the actual file, byte count,
checksum and screenshots in its private directory. Starting a separate authored
scenario and other file-selection branches remain open.

[Original case](cases/classic-scenario-file.json) · [Original evidence](observations/smac-gog-classic-scenario-file.json) · [Scenario Victory contract](classic-scenario-victory.md)

Run from the repository root in the original capture environment.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-file.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_file_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-scenario-file' \
  --output /tmp/smac-gog-classic-scenario-file.json \
  --timeout 480 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, run `python3 -m unittest test_classic_scenario_file`
for asset-free recording checks.
