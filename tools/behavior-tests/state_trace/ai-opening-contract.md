# Original AI opening turns

The `ai-opening-turns-v1` profile observes the stock seven-faction Gaians/Citizen
start on the same synthetic 40 × 80 flat-arid map used by the [natural startup
profile](reference-profile-contract.md). The original initializes the world
through the real setup controls. Both original PRNG input states are set to 1
immediately before leader confirmation. All later reads are passive.
The declared inputs hold ready human units and click the visible Turn Complete
control to advance the original across two opponent rounds. Known intervening
research prompts use the existing reference driver controls.

The trace includes the human player and all six computer factions at every
checkpoint. It enumerates all units and bases regardless of visibility, and
uses the [existing logical identities](reference-profile-contract.md) across
checkpoints. A new unit or city, compaction, or change of entity ownership
invalidates this bounded trace until identities can be established separately.
Unit positions are native staggered map coordinates. Orders retain their native
integer codes, movement spent is in thirds of a movement point, and damage is
the native damage counter. Every city retains its production ID and normalized
name from the live unit or facility table, accumulated whole minerals, Worker
and Doctor counts, and native worked-tile bit mask. Production IDs are native
signed integers. Positive or zero IDs index the unit table. Negative IDs index
the facility and secret-project table by absolute value. Every
player has its current research target, accumulated science points, and owned
technology IDs. The native year counter starts at 1 in Mission Year 2101.

The checkpoints record outcomes of AI movement, base management, production,
and research at stable human-phase boundaries. Remaining gaps include intermediate
choices and scoring, random draws, combat, diplomacy, and results for other maps,
factions, difficulties, and later turns.

## Capture

From the repository root, use a supported local GOG Alien Crossfire v2.0
installation, 32-bit-capable Wine, a Windows embeddable Python runtime for the
existing input and seed helpers, and the reference UI dependencies. The runner
creates a fresh private game, Wine prefix and display for each execution and
retains diagnostic snapshots under `--artifacts`. Keep that path outside the
checkout.

```sh
export SMAC_UI_WINDOWS_PYTHON_ROOT=/path/to/windows-embeddable-python
export PYTHONPATH=tools/behavior-tests
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-opening-turns.json \
  --reference-command 'python3 -m state_trace.ai_opening_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-ai-opening' \
  --output /tmp/smac-ai-opening-observations.json \
  --timeout 360
```

Set `TESSDATA_PREFIX` if the host OCR engine needs an explicit English data path.
The recorder requires two identical independent runs. Reference integrity is
validated separately from candidate agreement.
