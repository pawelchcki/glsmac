# Classic original map editor Save and Load

The classic Scenario Editor opens the Windows Save Map selector and its
original in-game Load Map selector. The trace measures the Windows directory,
file list, filename field, file type, five toolbar icons and both buttons. It
measures all six in-game list rows and icons, the selected file, filename field,
OK and Cancel. The in-game list's two longest stock names have glyph-location
measurements. The Windows list independently reads their names clearly.

Entering the declared private map name and pressing Cancel creates no file.
Pressing Save in the next attempt writes a real original `.MP` file.
Canceling Load preserves the selected Scout Patrol. Confirming the original
Load clears the Scout and occupant paints, retains the editor and the same
Mission Year 2101, and allows a new private map export.

The two private files have the original format version 5, stored dimensions
80×80, 3,200 tile records and 143,667 bytes. The original editor status paints
`40x80 Round`. Exports differ as complete files. Each comparison checks the
first four bytes of every tile record and finds those unchanged. All raw map
files and screenshots stay in the private temporary capture directory. The
trace includes 23 matching checkpoints from two fresh original classic runs.
It covers one map and one normal round trip, with native contents other than
the measured fields and invalid-file behavior open.

[Original case](cases/classic-map-file.json) · [Original evidence](observations/smac-gog-classic-map-file.json) · [Scenario Editor contract](classic-scenario-editor.md)

Run from the repository root in the original capture environment.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-map-file.json \
  --command 'python3 tools/behavior-tests/ui/classic_map_file_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-map-file' \
  --output /tmp/smac-gog-classic-map-file.json \
  --timeout 425 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, run `python3 -m unittest test_classic_map_file`
for the asset-free recording checks.
