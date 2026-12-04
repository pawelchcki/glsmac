const movement = #include('event/move_unit');
const leg = (plan) => {
	if (plan.phase == 1) { return [plan.target_x + 0,plan.target_y + 0]; }
	if (plan.phase == 3) { return [plan.origin_x + 0,plan.origin_y + 0]; }
	return [plan.waypoint_x + 0,plan.waypoint_y + 0];
};
const phase_after = (plan) => {
	if (plan.waypoint_x < 0) { return plan.phase == 1 ? 3 : 1; }
	return (plan.phase + 1) % 4;
};
return {
	// An endpoint clears the visible order for that capture. The retained
	// native plan still owns the return leg at the next turn.
	display_order:(unit) => {
		const order = unit.get_order(); if (order != 'AUTOMATE') { return order; }
		const plan = unit.get_automation();
		if (plan.command == 'patrol' && plan.cursor > 0) {
			const tile = unit.get_tile();
			if ((tile.x == plan.target_x && tile.y == plan.target_y) || (tile.x == plan.origin_x && tile.y == plan.origin_y)) { return 'NO_ORDERS'; }
		}
		return order;
	},
	decision:(game,unit,plan,search) => {
		const tile = unit.get_tile(); const aim = leg(plan); const tm = game.get_tm();
		const last = tm.get_tile(aim[0],aim[1]); const distance = tm.get_distance(tile,last);
		const query = {target_x:aim[0] + 0,target_y:aim[1] + 0};
		let next = null; let deviation = 9223372036854775807; let best_vertical = 0;
		// Among equally short passable edges prefer the one closest to the
		// straight leg. This keeps the direct horizontal preview on its row.
		const width = tm.get_map_width();
		let dx = aim[0] - tile.x; if (dx > width / 2) { dx -= width; } if (dx < 0 - width / 2) { dx += width; }
		const dy = aim[1] - tile.y;
		for (neighbor of tile.get_surrounding_tiles()) {
			const base = neighbor.get_base();
			if ((base == null || base.get_owner().id == unit.owner) && tm.get_distance(neighbor,last) < distance &&
				!#is_defined(movement.validate_at(game,unit,tile,neighbor))) {
				let sx = neighbor.x - tile.x; if (sx > width / 2) { sx -= width; } if (sx < 0 - width / 2) { sx += width; }
				const cross = sx * dy - (neighbor.y - tile.y) * dx; const off = cross * cross;
				const vertical = (neighbor.y - tile.y) * dy;
				if (off < deviation || (off == deviation && vertical > best_vertical)) {
					deviation = off; best_vertical = vertical; next = neighbor;
				}
			}
		}
		if (next == null) {
			const route = search(game,unit,query,true);
			if (route == null || route.hops == 0) { return {kind:'stop',action:'',x:tile.x + 0,y:tile.y + 0}; }
			next = tm.get_tile(route.first_x,route.first_y);
		}
		return {kind:'move',action:'',x:next.x + 0,y:next.y + 0};
	},
	advance:(game,unit,plan,step) => {
		const aim = leg(plan);
		if (step.x == aim[0] && step.y == aim[1]) { plan.phase = phase_after(plan); }
		const dst = game.tm.get_tile(step.x,step.y);
		for (neighbor of dst.get_surrounding_tiles()) {
			for (other of neighbor.get_units()) {
				if (other.owner != unit.owner && other.owner < 7 && (game.get_relationship(unit.owner,other.owner) / 16) % 2 == 1) {
					return false;
				}
			}
		}
		return true;
	},
};
