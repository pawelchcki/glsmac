# Original University Social Psych and Gaian Biogenetics in MY2112

The original seeded Citizen Gaian game repeats every settled all-player
checkpoint of the [Applied Physics route](ai-university-physics-completion-contract.md)
through MY2107. The prior bilateral Vendetta fixture remains in effect.
Subsequent actions use the original Hold and Turn Complete controls.
The University starts Social Psych with zero labs, then reaches two,
four, seven and nine at the MY2108–MY2111 checkpoints.

On the original MY2111 University turn, University Base (12,8) contributes
three labs. The original routine compares all twelve with a requirement
of ten, clears the Social Psych target and writes the University's
ownership bit for technology 4. The return from that advance still has
twelve accumulated labs. The enclosing research call resets labs to
zero, including the two above the threshold, and the next original
selector installs Planetary Networks (32). The native observation uses
the verified original call sites, current city pointer, matched stack
returns and an exact read of all ownership bytes around the award.

In the following human phase, the separate original Gaian Biogenetics
breakthrough appears. By this first visible checkpoint the University
has completed Social Psych, selected Planetary Networks and reset its
own labs. The Gaian player owns Biogenetics with eight labs and an
unset target. The original route continues through the breakthrough
report, Confirm Research Priorities, the Biogenetics milestone and the
Monuments gallery. Explore is the checked priority. The Gaian target
becomes 5 at the milestone and its labs still read eight. On return to
the map, the Gaian lab count is zero. The four measured screens describe
the Gaian award, while the University completion has its own native
caller and owner.

The record measures the original report and priority OK controls, the
four priority labels and checked states, the Biogenetics milestone and
Back and Close controls. Between the gallery and the settled map the
original camera changes from (19,67) to (19,71). The painted Gaia's
Landing label moves 96 pixels upward. The original viewport samples
also include the MY2108 Gaian Formers production notice and Formers HUD
label. Native city and unit locations and visibility masks cover every
recorded entity, with all seven factions and the 1,600-tile census.
University Base and its Scout remain outside Gaian visibility. Bounds
use 1024×768 top-left viewport pixels with half-open rectangles.
The trace samples stable frames and exact original call edges.
Animation timing, random draws and the cause of the camera change
remain outside this route.

## Re-record

From tools/behavior-tests, use a licensed GOG SMACX 2.0 installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-university-social-completion.json \
  --output /tmp/ai-university-social-completion.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_university_social_completion_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-university-social-completion-private"
python -m unittest test_ai_university_social_completion_reference
```

Original binaries, raw events and screenshots stay private.
