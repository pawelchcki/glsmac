# Original University Applied Physics research completion

The case uses the original seeded Citizen Gaian flat-arid opening with
the previously recorded bilateral Vendetta fixture. Through MY2103, its
all-player checkpoints match the frozen [alternate University research
trace](ai-university-research-variant-contract.md). This adds four normal
original rounds with Hold and the actual Turn Complete control. The
University begins by owning Biogenetics (0) and Information Networks (2).
Applied Physics (3) is the currently selected ongoing technology.

| Settled original Mission Year | Applied Physics labs | Active target |
| --- | ---: | --- |
| 2103 | 2 | Applied Physics |
| 2104 | 4 | Applied Physics |
| 2105 | 7 | Applied Physics |
| 2106 | 9 | Applied Physics |
| 2107 | 0 | Social Psych |

On the original native MY2106 University turn, University Base (12,8)
enters research with nine accumulated labs and contributes three. The
original comparison sees twelve labs against its actual threshold of ten.
The passing branch advances Applied Physics. It clears the active target,
writes the University's ownership bit for Applied Physics, and returns
with twelve labs still recorded. Within that same original research call,
the lab counter is reset to zero, including the two labs above the
threshold. The subsequent selector returns Social Psych (4), which
remains active at the settled MY2107 checkpoint.

The acquisition readback verifies one changed faction bit across all
original technology ownership rows. The pinned hardware observer guards
the original call sites, matching frame returns, city owner and native
base pointer. The loaded original technology definitions supply the four
names. This is the alternate normal acquisition, after the separate
year-one Biogenetics free advance in the preceding trace.

The record retains all seven players, their cities, units, treasuries,
research states, 56 directed status fields and the 1,600-tile census.
The native unit roster includes the additional Hive Scout at (1,3)
first seen at MY2105. University Base and the University Scout are
outside the Gaian visibility bit at the recorded endpoints. The original
Gaian view measures Gaia's Landing, Turn Complete and the Mission Year
glyphs in a 1024×768 viewport with top-left coordinates and half-open
bounds. The original turn control starts the watched round. Notification
timing, selector scores and further completion cycles remain open.

## Re-record

From tools/behavior-tests, use a licensed GOG SMACX 2.0 installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-university-physics-completion.json \
  --output /tmp/ai-university-physics-completion.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_university_physics_completion_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-university-physics-completion-private"
python -m unittest test_ai_university_physics_completion_reference
```

Original binaries, raw events and screenshots stay private.
