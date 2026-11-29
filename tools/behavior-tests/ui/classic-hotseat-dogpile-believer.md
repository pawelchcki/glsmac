# Original Dogpile Believer profile and reply

The capture repeats the original [seed 1 Dogpile route](classic-hotseat-dogpile-seeded.md)
and verifies its full native map at the pending Believer call. It uses
the original third option to display Sister Miriam's profile. The
original intelligence page shows the faction's diplomatic status, mood,
personality, interests, agenda, headquarters, energy, Council votes,
policies and the two visible relationships. The measurements include
nine technology rows and the five Believer base rows. Both runs show
300 energy and 23 Council votes.

Escape returns to the incoming call and restores the first option.
Accepting opens the original Believer greeting with the Obstinate title.
Confirming that greeting opens the original hostile reply with the
same title and a different body. Both original OK controls and the
rendered message lines are measured. The recorder checks the complete
native roster and map against the seed 1 prefix at each new checkpoint.

The original measurements use half-open top-left viewport pixels at
1024×768. The base rows link to their separately verified native tile
coordinates. The trace ends with the hostile reply open. It covers
the original rendered texts and existing map, with later diplomacy
responses and audio still open.

[Case](cases/classic-hotseat-dogpile-believer.json) ·
[Original observations](observations/smac-gog-classic-hotseat-dogpile-believer.json) ·
[Recorder](classic_hotseat_dogpile_believer_original.py) ·
[Evidence tests](../test_classic_hotseat_dogpile_believer.py)

## Repeat the capture

Use the [original runtime and seeded-route dependencies](classic-hotseat-dogpile-seeded.md#repeat-the-capture).

~~~sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-hotseat-dogpile-believer.json \
  --command 'python3 tools/behavior-tests/ui/classic_hotseat_dogpile_believer_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-dogpile-believer-raw' \
  --output /tmp/smac-gog-classic-hotseat-dogpile-believer.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_hotseat_dogpile_believer.py
~~~
