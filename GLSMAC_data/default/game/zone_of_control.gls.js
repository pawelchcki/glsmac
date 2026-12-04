const controlled = (game, actor, tile) => {
	if (tile.get_base() != null) { return false; }
	for (peer of tile.get_units()) { if (peer.owner == actor.owner && peer.id != actor.id) { return false; } }
	for (neighbor of tile.get_surrounding_tiles()) {
		for (other of neighbor.get_units()) {
			if (other.owner != actor.owner && other.is_land && other.owner < 7 &&
				(game.get_relationship(actor.owner,other.owner) / 16) % 2 == 1) { return true; }
		}
	}
	return false;
};
return (game, actor, from, to) => {
	if (actor.is_land != true || actor.owner >= 7 || #typeof(game.get_relationship) != 'Callable' ||
		from.is_land != true || to.is_land != true) { return false; }
	if (#typeof(actor.crosses_enemy_zoc) == 'Callable') { return actor.crosses_enemy_zoc(from,to); }
	if (#include('./unit_abilities').has(actor,4)) { return false; }
	// Probe teams bypass military control. A Scout on patrol takes the
	// contact edge, then the patrol controller interrupts its orders there.
	if (actor.def == 'ProbeTeam' || (actor.def == 'ScoutPatrol' && #typeof(actor.get_automation) == 'Callable' && actor.get_automation().command == 'patrol')) { return false; }
	return controlled(game,actor,from) && controlled(game,actor,to);
};
