# Original Politics activation on the next turn

This follow-up starts the same funded Gaian/Citizen Doctrine: Loyalty profile
as the [Politics UI trace](../ui/social-engineering-politics.md). The original
loads the seeded 40×80 flat-arid fixture, with a private Gaian source copy
that swaps `Ecology` for `DocLoy` and adds `ENERGY, 100`. Native readback
verifies technology ID 43 and 111 credits before the first action.

The matched cases open Social Engineering with E, choose Police State, and
either click OK or Cancel. Both hold every ready human unit, click the
original Turn Complete control, and reopen Social Engineering in Mission
Year 2102. They differ only at the OK versus Cancel action. The recorder
uses the same guarded original prompt handling as the opening turn trace.

The seven checkpoints in each case capture all seven factions, every
unit and base, current base projects, citizen and mineral state, and
research. For each faction the observer also retains current and pending
models and ratings, energy, and paid upheaval cost. The original panel
independently provides the draft and rendered Politics choices. On-map
native identities are tracked from the first checkpoint. This bounded
profile requires the same unit and city roster through the next turn.

## Results

Both fresh runs reproduced all 14 checkpoints. In the Confirm case, OK
leaves Frontier current and records Police State as pending at MY2101.
At MY2102, Police State and its ratings are current. Efficiency changes
from 2 to 0, Support from 0 to 2 and Police from −1 to 1. The Cancel case
stays on Frontier with its initial ratings. Both cases move from 111 to
112 credits with zero recorded paid upheaval cost.

The two scenarios have identical observed world projections in MY2102 apart
from the human's social-policy fields and the draft shown after reopening.
This scope covers one normal opening turn, one policy and the declared
Citizen fixture. Later switches, nonzero charges, refunds, allocation,
other factions and exact timing within the turn remain open.

[Cases](cases/social-politics-activation.json) ·
[Original observations](observations/smacx-gog-2.0-social-politics-activation.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data and
Windows Python helper from the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the private Windows helper directory.

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/social-politics-activation.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/social_activation_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-social-activation-raw' \
  --output /tmp/smac-social-politics-activation.json --timeout 310
python3 -m unittest discover -s tools/behavior-tests -p test_social_activation_reference.py
```
