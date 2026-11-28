# Original first-city Save and Load trace

The [case](cases/save-load.json) follows the original GOG Alien Crossfire 2.0
Gaian/Citizen game on the standard-rules seeded flat-arid 40 × 80 map. It
opens Save with Ctrl+S, cancels, opens Save again, types `TRACE.SAV`, and
confirms the save. It orders the human Scout Patrol to Hold, opens Load with
Ctrl+L, selects the original-created file and confirms the summary. The
[record](observations/smacx-gog-2.0-save-load.json) contains ten checkpoints
that agreed across two fresh original runs under Wine 11.20.

Cancel returns to the map with no `TRACE.SAV`. Confirming Save creates the
file and leaves the observed game state unchanged. Hold changes the Scout's
native order from 0 to 2. The Load summary identifies the Citizen game in
Mission Year 2101. After confirming Load, the Scout's order returns to 0 and
the observed game state equals the saved checkpoint.

The observer reads all seven factions and their units, bases, and research
regardless of player visibility. The bounded projection includes map size,
turn, unit position, order, damage, movement and work counters, base
population, project and mineral store, Worker and Doctor counts, and
technology ownership, target and progress. It separately records the rendered
dialog stage and whether the private test file exists. The original writes
and reads the file through its own controls. The capture retains no save
binary or original pixels in the repository.

This case covers one new filename and one same-process Load. Overwrite,
cancelled Load, other directories, invalid saves, fresh-process loading,
later-year state and unprojected fields remain open.

## Re-record

Supply the same installed executable, Wine/Xvfb, Tesseract, Pillow and Windows
Python helper used by the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/save-load.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/save_load_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-save-load-raw' \
  --output /tmp/smac-save-load-observations.json --timeout 190
python3 -m unittest discover -s tools/behavior-tests -p 'test_save_load_reference.py'
```
