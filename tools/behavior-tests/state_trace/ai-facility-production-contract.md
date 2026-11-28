# Original University Recycling Tanks selection

The pinned GOG SMACX 2.0 executable runs the Citizen Gaian seven-faction opening on the existing 40×80 farm/resource map with RNG seed 1. The player founds the first Gaian city, then uses Hold and End Turn through MY2117. The case declares the seeded map and ordinary UI route. University Base follows its original AI queue and resource accounting. The observer reads its facility bits, queue, minerals, and energy without editing them.

The native target is the University Base owned by faction slot 3 at `(12,8)`, in base slot 2. The original definition tables bind signed queue project `-3` and installed facility ID `3` to Recycling Tanks, unit project `2` to Scout Patrol, and unit project `1` to Formers. Bit 3 of the first installed-facility byte corresponds to facility ID 3. A native slot is an index within this capture. A settled checkpoint retains all seven players, their research, treasury balances, bases, and units. The first city also retains the native census of the declared map. MY2112 through MY2114 share the same ordinary path as the earlier rival Colony Pod capture.

The observer pairs production, project selection, and queue-change entries with their verified native return edges. It scopes hits to the original current base and active University faction, verifies the target's saved stack and fixed call sites, and checks the signed value passed from project selection to the queue change. A fourth hardware register watches stores to the first installed-facility byte on the original main thread. The guest restores the original debug registers when done. The trace turn index is the native year index during the processing of the next settled year. For example, turn 12 events occur between the settled MY2112 and MY2113 checkpoints.

| Observation | Project | Stored minerals | Recycling Tanks |
| --- | --- | ---: | --- |
| MY2112 settled | Scout Patrol | 8 | Absent |
| First selection inside production | Scout Patrol retained | 11 | Absent |
| Second selection inside production | Recycling Tanks selected and committed | 1 | Absent |
| MY2113 settled | Recycling Tanks | 1 | Absent |
| MY2114 settled | Recycling Tanks | 4 | Absent |
| MY2116 settled | Recycling Tanks | 10 | Absent |
| Production return before MY2117 | Recycling Tanks | 13 | Absent |
| Subsequent selection before MY2117 | Formers selected and committed | 13 | Absent |
| MY2117 settled | Formers | 13 | Absent |

The MY2113 census adds a Scout Patrol in unit slot 14, owned by the University and homed to University Base. The production calls show when minerals accumulate and when the stock drops. University treasury is constant across each of the four paired selection and queue changes. The watched facility byte stays at `2`, with zero write hits in the armed main-thread interval. The trace establishes the order and effects of the selection and replacement. Facility installation, AI project scoring, and the causes of treasury changes elsewhere in the turn remain open.

From `tools/behavior-tests`, record two isolated original runs with a compatible Windows Python, Wine and locally supplied game installation. Keep the raw debugger stream and game directory in private temporary storage.

```sh
export SMAC_UI_WINDOWS_PYTHON_ROOT=/path/to/windows-python
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-facility-production.json \
  --command 'python -m state_trace.ai_facility_production_original --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/original-ai-facility' \
  --repeat 2 --timeout 480 --output /tmp/ai-facility-observations.json
```

The normalized evidence is [smacx-gog-2.0-ai-facility-production.json](observations/smacx-gog-2.0-ai-facility-production.json). `test_ai_facility_production_reference.py` checks the native event ordering and queue forwarding against the saved checkpoints and the separately recorded branch.
