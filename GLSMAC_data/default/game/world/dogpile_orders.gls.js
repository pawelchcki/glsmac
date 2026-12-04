// Initial Believer ground orders. The trace exposes the garrisons and mobile
// formations, but leaves intermediate AI choices open. Route over live tiles
// and use the game RNG to break patrol ties.
const move = #include('../event/move_unit');
const own = (base,unit) => { return base != null && base.get_owner().id == unit.owner; };
const choose = (game,unit) => {
	const scenario = game.get('scenario_settings');
	if (#typeof(scenario) != 'Object' || scenario.stock != 'dogpile' || game.get_turn() != 2 ||
		game.get_player(unit.owner).get_faction().id != 'BELIEVERS') { return null; }
	const src = unit.get_tile(); const base = src.get_base(); const tm = game.tm;
	const design = unit.def;
	if (design != 'ColonyPod' && design != 'ProbeTeam' && design != 'Dogpile402' && design != 'Dogpile384' &&
		design != 'Dogpile395' && design != 'Dogpile401') { return null; }
	const key = 'dogpile_march_' + #to_string(unit.id);
	let plan = game.get(key);
	if (!#is_defined(plan)) {
		let capital = null; let nearest = null; let distance = 999; let staging_range = 999; let staging = [];
		for (city of game.bm.get_bases()) {
			const tile = city.get_tile();
			if (own(city,unit)) {
				if (city.has_facility('HEADQUARTERS')) { capital = tile; }
				if (tile.y > src.y && !city.has_facility('HEADQUARTERS')) {
					const travel = tm.get_distance(src,tile);
					if (travel < staging_range) { staging_range = travel; staging = []; }
					if (travel == staging_range) { staging :+ [tile.x + 0,tile.y + 0]; }
				}
			} else if ((game.get_relationship(unit.owner,city.get_owner().id) / 16) % 2 == 1) {
				const range = tm.get_distance(src,tile);
				if (range < distance) { nearest = tile; distance = range; }
			}
		}
		if (capital == null || nearest == null) { return null; }
		let target = null;
		if (design == 'Dogpile401' || (own(base,unit) && src == capital)) { return {hold:true}; }
		if (design == 'ProbeTeam') {
			if (distance <= 3 || #sizeof(staging) == 0) { return {stop:true}; }
			const index = game.random.get_int(0,#sizeof(staging) - 1); const pos = staging[index];
			target = tm.get_tile(pos[0],pos[1]);
		} else if (design == 'Dogpile384') {
			// A mobile defender can claim a morale upgrade while screening its HQ.
			for (site of capital.get_surrounding_tiles()) {
				if (site.is_land && site.features.monolith && !unit.monolith_upgrade) { target = site; break; }
			}
			if (target == null) { target = capital; }
		} else if (design == 'ColonyPod') {
			// Expand away from the established capital along the same latitude.
			const width = tm.get_map_width(); let delta = src.x - capital.x;
			if (delta > width / 2) { delta -= width; } if (delta < 0 - width / 2) { delta += width; }
			target = tm.get_tile((src.x + (delta < 0 ? (0-2) : 2) + width) % width,src.y);
		} else if (design == 'Dogpile402' && src.y < capital.y) {
			target = capital;
		} else {
			if (design == 'Dogpile402' && distance >= 5) { return {hold:true}; }
			target = nearest;
		}
		plan = [target.x + 0,target.y + 0]; game.set(key,plan);
	}
	const target = tm.get_tile(plan[0],plan[1]); const range = tm.get_distance(src,target);
	if (range == 0) {
		// Reinforcing a friendly city finishes the march. The move into the
		// city has already been paid; arriving issues no additional order.
		if (own(base,unit) && unit.get_def().combat.kind == 'conventional') { return null; }
		if (design == 'Dogpile384' && src.features.monolith && !unit.monolith_upgrade) { unit.use_monolith(true); }
		return {stop:true};
	}
	let best = (0-999); let edges = [];
	for (edge of src.get_surrounding_tiles()) {
		const city = edge.get_base(); const next_range = tm.get_distance(edge,target);
		if (next_range >= range || (city != null && !own(city,unit)) ||
			#is_defined(move.validate_at(game,unit,src,edge))) { continue; }
		let score = (0 - next_range) * 4;
		if (edge.terraforming.road || own(city,unit)) { score += 2; }
		if (edge.features.unity_pod && design == 'Dogpile402') { score += 3; }
		if (score > best) { best = score; edges = []; }
		if (score == best) { edges :+ [edge.x + 0,edge.y + 0]; }
	}
	if (#sizeof(edges) == 0) { return {stop:true}; }
	const chosen = #sizeof(edges) > 1 ? game.random.get_int(0,#sizeof(edges)-1) : 0;
	const pos = edges[chosen]; const decision = {}; decision.tile = tm.get_tile(pos[0],pos[1]); return decision;
};
const hold_garrison = (game,unit) => {
	if (game.get_turn() != 2 || (unit.def != 'Dogpile396' && unit.def != 'Dogpile404' && unit.def != 'Dogpile405')) { return; }
	if (!own(unit.get_tile().get_base(),unit) || game.get_player(unit.owner).type != 'computer') { return; }
	unit.set_order('HOLD'); unit.movement = 0.0; unit.moved_this_turn = true;
};
return {choose:choose,hold_garrison:hold_garrison};
