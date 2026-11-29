# Original Alien Crossfire opening movie startup

Fresh original Alien Crossfire processes use the same installed assets and
Wine environment with `DisableOpeningMovie` set to 0 and 1. Wine's file
diagnostics report the original lookup and discovery of `movies/openingx.wve`
with playback enabled. Wine then reports an unhandled page fault on the
same thread. Movie opening, frame bounds, playback, audio and skip remain
unverified. The diagnostic publishes event order and the relative asset path.
Raw logs, clocks and native addresses stay in private capture storage.

With the movie disabled, the original reaches its title menu with Start
Game selected and no matching file lookup before the measured checkpoint.
The seven title controls include measured glyph bounds in 1024×768 viewport
pixels. This startup boundary precedes game-world creation.

[Inputs](cases/opening-movie-request.json) ·
[Recorder](opening_movie_request_original.py) ·
[Observations](observations/smacx-gog-2.0-opening-movie-request.json) ·
[Asset-free tests](../test_opening_movie_request.py)

The reference command uses `-m ui.opening_movie_request_original` with
`compare.py record`, the pinned original assets, Wine, and a private artifact
directory. Use `--repeat 2` to require independent original executions.
