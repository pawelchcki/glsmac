// Plan defenses along the road out of an arid capital. A sensor can cover
// the city from two steps away without using one of its productive squares.
const work = #include('terraforming');
const move = #include('event/move_unit');
const coverage = #include('terraforming_support').coverage;
const rule = #include('terraforming_rules');
const can_work = (game,unit,action) => {
	return !#is_defined(work.eligible(game,unit,action)) && !work.needs_confirmation(game,unit,action);
};
return (game,unit) => {
	const tile = unit.get_tile(); const tm = game.get_tm();
	const rules = game.get('terraforming_rules');
	if (!#is_defined(rules) || !#is_defined(rules.sensor) || tile.features.xenofungus || tile.moisture != 1) { return null; }
	const sensor = rule.for_tile(rules,tile,'sensor');
	if (!sensor.enabled || #is_defined(work.prerequisite_error(game,unit.owner,sensor.prerequisite))) { return null; }
	let home = null; let distance = 0;
	for (base of game.get_bm().get_bases()) {
		if (base.get_owner().id == unit.owner) {
			const d = tm.get_distance(base.get_tile(),tile);
			if (home == null || d < distance) { home = base; distance = d; }
		}
	}
	if (home == null || distance > 2) { return null; }
	const center = home.get_tile(); const flags = tm.get_terraforming(tile.x,tile.y);
	if (flags.farm || flags.mine || flags.solar || (tile.get_base() != null && tile != center)) { return null; }
	const city_covered = #sizeof(coverage(game,unit.owner,center)) > 0;
	if (!city_covered && tile.get_base() == null && flags.road) {
		if (flags.forest && can_work(game,unit,'sensor')) { return {work:'sensor'}; }
		const city_tiles = home.get_workable_tiles();
		let workable = false;
		for (candidate of city_tiles) { if (candidate == tile) { workable = true; break; } }
		if (!workable && distance == 2 && can_work(game,unit,'sensor')) { return {work:'sensor'}; }
		// Continue the radial road to the edge of sensor range. At a pole
		// the road ends at the inner square and the Former can plant there.
		const home_edges = tm.get_terrain_state(center.x,center.y).neighbors;
		for (direction in home_edges) {
			const edge = home_edges[direction];
			if (edge != null && edge.x == tile.x && edge.y == tile.y) {
				const next = tm.get_terrain_state(tile.x,tile.y).neighbors[direction];
				if (next != null) {
					const dest = tm.get_tile(next.x,next.y);
					let city_square = false;
					for (candidate of city_tiles) { if (candidate == dest) { city_square = true; break; } }
					if (!city_square && dest != tile && dest.get_base() == null && #sizeof(dest.get_units()) == 0 &&
						!#is_defined(move.validate_at(game,unit,tile,dest))) {
						const step = {}; step.tile = dest; return step;
					}
				}
			}
		}
	}
	if (!city_covered || #sizeof(home.get_worked_tiles()) > 0) {
		if (flags.forest && !flags.sensor && #sizeof(coverage(game,unit.owner,tile)) == 0 && can_work(game,unit,'sensor')) {
			return {work:'sensor'};
		}
		return null;
	}
	// Once the perimeter is covered, improve a vacant adjacent square
	// that also extends it. Route back along connected roads when possible.
	const edges = tm.get_terrain_state(center.x,center.y).neighbors;
	for (direction of ['NE','E','SE','S','SW','W','NW','N']) {
		const edge = edges[direction];
		if (edge == null) { continue; }
		const target = tm.get_tile(edge.x,edge.y);
		if (!target.is_land || target.features.xenofungus || target.get_base() != null || target.has('working_pop') ||
			(target != tile && #sizeof(target.get_units()) > 0) || #sizeof(coverage(game,unit.owner,target)) > 0) { continue; }
		if (target == tile) {
			// A bare work site outside the road corridor needs a yield first.
			if (!flags.forest && can_work(game,unit,'forest')) { return {work:'forest'}; }
			if (flags.forest && can_work(game,unit,'sensor')) { return {work:'sensor'}; }
			return null;
		}
		const plan = {target_x:target.x + 0,target_y:target.y + 0};
		const route = #include('terraforming_automation').search(game,unit,plan,true);
		if (route != null) { const step = {}; step.tile = tm.get_tile(route.first_x,route.first_y); return step; }
	}
	return null;
};
