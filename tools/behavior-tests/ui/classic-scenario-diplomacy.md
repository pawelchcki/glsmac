# Classic Scenario Editor faction diplomacy

Two fresh original classic `terran.exe` runs under Wine 11.20 match the
Gaian landing prefix and 36 new checkpoints. Accepting the Scenario
Editor activation warning enables **Edit Faction Diplomacy**.
[Landing](classic-landing-locations.md),
[case](cases/classic-scenario-diplomacy.json),
[original evidence](observations/smac-gog-classic-scenario-diplomacy.json).

The actor chooser displays all seven factions and defaults to Gaians.
Selecting Hive and pressing Cancel returns to the editor. The Commlink
panel still shows the same six leaders and status lines, and reopening
the actor chooser restores Gaian focus.

The Gaian diplomacy panel opens with Hive selected and all 13 boxes
clear. Turning on **Commlink** changes the Hive row's checkbox.
Switching to University shows clear boxes. Returning to Hive restores
the checked Commlink. Selecting **Treaty** and choosing OK returns to
the editor, where Commlink shows **TREATY** beside Yang. The other
five Commlink rows are unchanged.

Opening **Diplomacy for Hive** shows Gaians selected and both boxes
checked from the reverse perspective. **Clear** removes both marks.
After OK, the Commlink Treaty label is gone, and reopening the Gaian
panel confirms that both boxes are clear. The route ends on the editor
map at MY2101 with the Scout showing No Orders.

| Original element | Measured viewport bounds |
| --- | --- |
| Edit Faction Diplomacy command | [140, 421, 427, 441] |
| Faction chooser frame / list frame | [200, 265, 823, 504] / [209, 302, 812, 462] |
| Faction chooser OK / Cancel | [213, 474, 508, 494] / [514, 474, 809, 494] |
| Diplomacy panel / partner list frame | [133, 185, 891, 583] / [137, 216, 381, 555] |
| Unchecked Commlink / Treaty marks | [517, 220, 533, 236] / [517, 292, 533, 308] |
| Clear / OK | [513, 559, 699, 579] / [701, 559, 887, 579] |
| Commlink panel frame / Yang Treaty glyphs | [891, 363, 1020, 513] / [974, 369, 1015, 376] |

The record measures both partner lists, all 13 checkbox marks and
their labels, all four editor footer controls, and the six Commlink
names, Council, and vote readout. Bounds are unscaled 1024×768 viewport
pixels with a top-left origin and exclusive right and bottom edges.
Each run checks visible treasury and selected tile labels while their
panes are exposed. The checked marks and Treaty status describe the
original paint for this pair. Hidden relationship storage and its
exact write timing, ordinary contact discovery, live negotiations,
other checkbox effects, Atrocity, and Integrity remain outside this
route.
[Recorder](classic_scenario_diplomacy_original.py),
[evidence tests](../test_classic_scenario_diplomacy.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-diplomacy.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_diplomacy_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-diplomacy-raw' \
  --output /tmp/smac-classic-scenario-diplomacy.json --timeout 490 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_diplomacy.py
```
