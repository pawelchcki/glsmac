# Planet Buster terrain lowering

The planetary suite includes 167 repeat-2 cases for the surviving-warhead terrain
checkpoint. Each case enters the original `planet_busting` crater stage with an
impact position and an already-decided count of 0–4 lowering passes. The game
sets its active flag, invokes `world_lower_alt` for each pass, and runs its
own altitude, contour, terrain item, rockiness and neighbor adjustments. The
stop is immediately before the subsequent world regeneration call. The other
planetary stages cover the source of the reactor field and the blast sweep.

## Inputs

Fixtures use an unoccupied staggered 12×8 map at turn 50, under zero sea-level
offset. The center and surrounding tiles independently have altitude classes
0–6. Center positions include the interior, both map corners, and a horizontal
edge. Flat and wrapping maps have the same polar boundaries. All tiles are
visible to all factions. Synthetic land starts rocky, with a road and a mine.
Water has no improvements. Each of the seven faction item memories agrees
with the actual tile at entry. No bases, vehicles, landmarks or active map
windows are present. The map seed is 19. Synthetic contour bands span 24
contour units, and each contour starts 6 units above its lower band edge.
The separately supplied unsigned CRT random seed is read by the original
random routine in a single initialized thread.

## Output

Each completed lowering call contributes its center altitude class, contour
and post-call CRT seed. After the final call, `changed_tiles` lists the new
values of all changed fields, in staggered row order. Together with the input
fixture these deltas reconstruct all 44 bytes of each tile, including the
seven faction item memories. `seed` is the final unsigned CRT state.
`map_flags` is the original map update flag word, and
`planet_busting_active` is the corresponding original battle flag.

Starting at (0,0) at level 3, with level-4 surroundings and seed 0, one pass
lowered the center to level 2, set its contour to 62 and cleared its road,
mine and seven item memories. The flat map showed four changed tiles. The
wrapped map also changed (10,0) and (11,1). At the floor, further passes
returned without deforming the map or consuming random draws.

This checkpoint ends before world regeneration, animation, sound and the
subsequent sweep through units and bases. Damage to inhabited settlements,
landmark removal at an existing landmark and region relabeling during
regeneration fall outside these terrain cases.
