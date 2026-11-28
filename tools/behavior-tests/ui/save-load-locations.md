# Original Save, Load, and load summary locations

This case reuses the [original first-city persistence controls](../state_trace/save-load-contract.md).
It records Save opening, reopening after cancellation, the typed filename,
the Load selector, and the loaded game summary before confirmation.

The [recording](observations/smacx-gog-2.0-save-load-locations.json) uses
unscaled 1024 × 768 viewport pixels with an upper-left origin. Bounds are
`[left, top, right, bottom]`; the right and bottom edges are exclusive.
Each element identifies its measurement and the enclosing parent. The recorder
uses painted differences against the same viewport before the dialog opens to
measure the shell. The visible outline follows the contiguous painted outline
strokes. The visible file list encloses its shown row icons, labels, and
selection band. An unselected row's bounds enclose only its visible icon and
label.

| Element | Measured bounds |
| --- | --- |
| Save and Load selector shell | `[331,154,693,555]` |
| Filename field | `[362,476,662,496]` |
| Default Save row highlight | `[359,186,664,202]` |
| Selected Load filename row | `[359,230,664,246]` |
| Load summary shell | `[172,255,851,555]` |
| Summary portrait frame | `[200,287,331,444]` |
| Summary information panel | `[336,287,824,336]` |
| Summary OK and Cancel | `[206,459,508,479]` and `[514,459,816,479]` |

Save opens on the parent directory row with a selected default filename.
Typing changes the displayed filename to `TRACE.SAV` and removes the text
selection. The Load selector shows that file as an additional, selected row,
and its filename is selected in the field. The recorder detects and excludes
the blinking caret column from the stationary text and selection geometry.

The summary separately measures the caption, portrait frame, leader and
faction text, mission year, and each button and its glyphs. The five
checkpoints contain 90 element measurements in each of two independently
matching original runs. Hidden hitboxes, scrolling, further folder contents,
other viewport sizes, and caret timing remain outside these observations.

## Re-record

Use the same Wine, Windows Python helper, and assets as the
[persistence case](../state_trace/save-load-contract.md).

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/save-load-locations.json \
  --command 'python3 tools/behavior-tests/ui/save_load_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-save-load-location-raw' \
  --output /tmp/smac-save-load-location-observations.json --timeout 300 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_save_load_locations.py'
```
