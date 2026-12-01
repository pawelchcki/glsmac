# Original Alien Crossfire TCP/IP Host and Join

Two fresh pairs of the pinned GOG Alien Crossfire original, each using Wine
11.20 and its own loopback-only namespace, reproduced the same 16 checkpoints.
Each pair used two private original game copies, Wine prefixes and Xvfb
displays. The Host copy remained running through the Join attempt. The first
menus in both copies match the content, focus and measured geometry in the
[existing original multiplayer setup](multiplayer-locations.md).
[Scenario input](cases/tcp-loopback.json) and
[normalized original evidence](observations/smacx-gog-2.0-tcp-loopback.json).

## Observed route

- Host confirmed Internet TCP/IP and the selected Host row. The original
  opened **Host Multiplayer Game** at `[261,315,763,452]`. The initial Game
  Name and Player Name slots show blank markers. Actual pointer input and
  typing painted `Trace Session` and `Trace Host` in succession. The active
  caret moved from one field to the other. OK returned to the title with
  Multiplayer highlighted.
- Join selected the Join row and opened **Join Multiplayer Game** at
  `[261,327,763,441]`. The original showed one name slot. Pointer input and
  typing painted `Trace Guest` and its caret. OK exposed **Game Not Found**
  at `[261,333,763,435]`, with **No game was found.**, **Try Again** and
  **OK**. Try Again made a second enumeration attempt and produced the
  same measured modal. OK returned to the title with Multiplayer highlighted.
- The pinned Wine DirectPlay trace shows that Host loaded
  `dpwsockx.dll` as the Internet TCP/IP provider. The provider emitted
  `DPWSCB_Open session creation is not yet supported`, followed by
  `DP_SecureOpen Unable to open session: DPERR_UNSUPPORTED`. Both Join
  attempts reached `DP_IF_EnumSessions` and reported
  `DPWSCB_EnumSessions sendto() failed` in Wine. These messages describe the
  tested runtime in the isolated network. No session list, endpoint field,
  lobby or connected multiplayer state was observed at the sampled boundaries.

Rectangles use the unscaled 1024 × 768 viewport with a top-left origin and
exclusive right and bottom edges. Measurement covers the visible window,
caption, input pane, labels, blank markers or typed glyphs, sampled focus
carets, button fills and labels, and the error message. The seven new form and
error checkpoints contain 76 viewport rectangles. Caret rectangles
show the painted focus and carry no blink timing. The evidence contains no
private screenshots, process IDs, socket handles or raw Wine output.

## Re-record

The adapter requires `ip`, a Linux user/network/UTS namespace, the pinned
original assets and Wine 11.20, Xvfb, ImageMagick, xdotool, Pillow and English
Tesseract data. Make a local wrapper that sets the isolated hostname and
enables the sole loopback interface. Pass the wrapper as part of the runner
command so each repetition starts a fresh namespace.

```sh
#!/bin/sh
exec unshare --user --map-root-user --net --uts sh -c '
  hostname localhost &&
  ip link set dev lo up &&
  exec /path/to/venv/bin/python "$@"
' sh "$@"
```

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/tcp-loopback.json \
  --command 'sh /path/to/loopback-wrapper.sh tools/behavior-tests/ui/tcp_loopback_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-tcp-loopback' \
  --output /tmp/smac-tcp-loopback.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_tcp_loopback_reference.py'
```
