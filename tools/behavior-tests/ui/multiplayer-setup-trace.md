# Original multiplayer setup controls

One [input sequence](cases/multiplayer-setup.json) records the original
GOG Alien Crossfire 2.0 multiplayer setup at 1024 × 768 under Wine 11.20.
The [record](observations/smacx-gog-2.0-multiplayer-setup.json) has ten
checkpoints that agreed across two independent runs. The observer reads
the rendered menu and dialog captions, option labels, highlights and buttons.

The service chooser displays four DirectPlay transports and
Hotseat/Play-by-Email. It initially highlights Internet TCP/IP. The highlight
stays on TCP/IP after the recorder sends End. Enter opens Host or Join
Session with Host highlighted. Clicking Join changes the highlight and
Cancel returns to the main menu with Multiplayer selected.

Reopening displays the TCP/IP default again. Choosing Hotseat/Play-by-Email
and confirming displays New Multiplayer Game, Multiplayer Scenario and
Load Multiplayer Game, with New highlighted. Escape returns to the main menu.
Session creation, lobby and player configuration, network connections, and
subsequent human turns remain open.

## Re-record

Use the supported local installation and the [original UI capture
dependencies](README.md#optional-rendered-discovery-and-integration).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/multiplayer-setup.json \
  --command 'python3 tools/behavior-tests/ui/multiplayer_setup_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-multiplayer-raw' \
  --output /tmp/smac-multiplayer-setup.json --timeout 190
python3 -m unittest discover -s tools/behavior-tests -p 'test_multiplayer_setup_reference.py'
```
