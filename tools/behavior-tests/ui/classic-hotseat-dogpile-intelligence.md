# Original Dogpile intelligence list focus and scrolling

The capture repeats the three verified steps that open the original
[Believer intelligence profile](classic-hotseat-dogpile-believer.md).
The native seeded map and all actor records match before and after each
added interaction.

Actual base clicks highlight The Hand of God and then Righteous Sentence.
The technology list keeps Biogenetics selected during the two base
clicks. Clicking Nonlinear Mathematics then changes only the technology
selection. The recorded Arrow Down, End, and Home inputs retain the
selected rows and paint in these focus states.

Four consecutive wheel-down events advance the technology list by four
rows while room remains. The capture follows the list through all 35
names shown in this profile. Nonlinear Mathematics remains highlighted
as it moves from visible row nine to row five and then row one. Later
pages show no highlight while the item is above the visible area.
The last distinct page shows only Optical Computers. Further downward
scrolling leaves that page in place. Scrolling to the top restores the
Nonlinear Mathematics highlight. Escape restores the original call
with its first option selected.

The trace measures all visible technology and base glyphs at each
checkpoint and the pixel rectangle that changes between successive
list views. Both lists use half-open unscaled top-left viewport pixels
at 1024×768. The base rows also retain their native map-tile coordinates.
The scope is the displayed original Hive intelligence record for this
Believer encounter.

[Case](cases/classic-hotseat-dogpile-intelligence.json) ·
[Original observations](observations/smac-gog-classic-hotseat-dogpile-intelligence.json) ·
[Recorder](classic_hotseat_dogpile_intelligence_original.py) ·
[Evidence tests](../test_classic_hotseat_dogpile_intelligence.py)

## Repeat the capture

Use the [pinned original runtime and helper](classic-hotseat-dogpile-seeded.md#repeat-the-capture).

~~~sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-hotseat-dogpile-intelligence.json \
  --command 'python3 tools/behavior-tests/ui/classic_hotseat_dogpile_intelligence_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-dogpile-intelligence-raw' \
  --output /tmp/smac-gog-classic-hotseat-dogpile-intelligence.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_hotseat_dogpile_intelligence.py
~~~
