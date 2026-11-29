# Classic original special scenario rules

The pinned original classic game exposes 15 Special Scenario Rules. The trace
measures their checkboxes, row plates and labels, together with OK and Cancel.
Cancel discards the draft that restricts Colony Pod production and Social
Engineering. Confirming the same two settings retains both marks on reopening.

After closing the editor, the original HQ menu omits Social Engineering. The
other commands and separators keep their original order. The original city
production chooser offers Scout Patrol, Formers, Stockpile Energy and The
Weather Paradigm. The fifth cell and all remaining cells are empty, and the
focus stays on Formers. Cancel retains the Formers project and all eight empty
waiting queue rows. The original map HUD is restored.

Two fresh original runs match across 29 checkpoints with half-open rectangles
in 1024×768 viewport pixels. The case records the two active restrictions
and their visible availability effects in a stock Gaian opening. Other rules,
AI enforcement and already built Colony Pods remain open.

[Original case](cases/classic-scenario-rules.json) · [Original evidence](observations/smac-gog-classic-scenario-rules.json) · [Classic menu contract](classic-menu-modes.md)

Run from the repository root in the original capture environment.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-rules.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_rules_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-scenario-rules' \
  --output /tmp/smac-gog-classic-scenario-rules.json \
  --timeout 450 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, run `python3 -m unittest test_classic_scenario_rules`
for the asset-free recording checks.
