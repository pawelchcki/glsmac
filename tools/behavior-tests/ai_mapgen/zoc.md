# Zone of control on occupied tiles

`map.zone_of_control.v1` contains 1,425 cases. Each observes the original integer returns from `zoc_any`, `zoc_veh`, `zoc_sea` and `zoc_move` for one query tile and observer faction. Zero means no controlling faction. Codes 1 through 8 identify faction slots 0 through 7. A native-lifeform owner in slot 0 therefore remains distinguishable from an empty result.

## World and occupants

The 12 × 8 synthetic world uses staggered coordinates. X and Y have the same parity. X runs from 0 to 11 and Y from 0 to 7. The fixture supplies map width, half-width, height, flat/wrapping flag and a complete tile array. Unspecified tiles have zero item bits. Direction offsets are read from the pinned executable's own tables.

The query tile has an altitude band and an optional base-owner slot. Up to eight other tiles can contain a base marker, an ordered stack of one to three vehicles of the same faction, or both. Each occupied tile has its own altitude and owner. Vehicle records carry coordinates, owner, per-faction visibility bits, the invisible flag, and links to the preceding and following vehicle. The fixture supplies the multiplayer-active flag and the observer's eight directed relations (none, pact, treaty or vendetta). Bases are represented by their map markers. These queries require no base records.

## Matrix and observations

- Single occupants cover all eight neighboring coordinates, faction slots 0 through 7, four relations and three occupancy patterns. An adjacent native base on its own produces `zoc_any = 1` and zero for the other three queries.
- Every pair of neighboring coordinates is occupied in both owner orders, with a base-only or vehicle first occupant. At (6, 4) with vehicles of factions 2 at (4, 4) and 6 at (5, 3), the four results in the order above are **3, 7, 3, 3**.
- Stacked and single vehicles exercise single-player and multiplayer visibility, an observer bit or a foreign bit, query tiles with bases, and the land/shelf boundary at bands 3 and 2. A hidden leading vehicle can precede a visible vehicle. A base at the query coordinate can suppress the move-specific result.
- Seam, cap and distant occupied tiles cross flat/wrapping geometry with altitude bands 0, 2, 3 and 7. A faction-7 vehicle at (10, 2) is visible to the four queries at (0, 2) on the wrapping land fixture. All four return zero in the flat counterpart.

The recorder executes four independent calls on identical inputs. The outputs describe control at the query coordinate. Pathfinding, entry into a destination, issuing orders, combat and rendered borders require other traces.
