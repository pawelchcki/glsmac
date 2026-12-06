const movement = #include('event/move_unit');
const offline = #include('computer_production').offline;
const steps = [[0,2],[(0-2),0],[2,0],[0,(0-2)],[1,1],[1,(0-1)],[(0-1),(0-1)],[(0-1),1]];
const key = (unit) => { return 'colony_order_' + #to_string(unit.id); };
const owner = (game,unit) => {
	for (p of game.get_players()) { if (p.id == unit.owner && p.type == 'computer') { return p; } }
	return null;
};
// The ridge route establishes a viable moist approach to a rainy founding site.
// Flat arid travel preserves a heading with room for a surveying run. A Pod
// approaching a pole can turn laterally along the wrapped map. The eight-edge
// lookahead is application policy; the traces measure only route endpoints.
const plan = (game,unit) => {
	if (unit.def != 'ColonyPod' || !unit.needs_orders() || unit.moved_this_turn || unit.movement <= 0.0 ||
		owner(game,unit) == null || unit.get_tile().is_locked()) { return null; }
	const src = unit.get_tile();
	if (src.moisture >= 2 && !#is_defined(game.validate_found_base(unit.id,unit.owner))) { return {found:true}; }
	const tm = game.get_tm(); const width = tm.get_map_width(); const height = tm.get_map_height();
	const previous = game.get(key(unit)); const heading = #is_defined(previous) ? previous.heading : null;
	let best = null; let score = (0 - 1);
	for (delta of steps) {
		const x = (src.x + delta[0] + width) % width; const y = src.y + delta[1];
		if (y < 0 || y >= height) { continue; }
		const tile = tm.get_tile(x,y);
		if (tile.get_base() != null || #is_defined(movement.validate_at(game,unit,src,tile))) { continue; }
		const dy = delta[1];
		let room = 8;
		if (dy > 0) { room = #min(8,(height - 1 - src.y) / dy); }
		if (dy < 0) { room = #min(8,src.y / (0 - dy)); }
		const quality = tile.moisture * 32 + room * 2 + (heading == delta ? 1 : 0);
		if (quality > score) {
			score = quality; best = {found:false,direction:#clone(delta),x:x + 0,y:y + 0};
		}
	}
	return best;
};
const step = (e,unit) => {
	const args = {}; args.game = e.game; args.caller = unit.owner + 0;
	args.data = {}; args.data.unit = unit; args.data.tile = e.game.tm.get_tile(e.data.x,e.data.y); return args;
};
const validate = (e) => {
	const game = e.game; const d = e.data;
	if (e.caller != 0 || !offline(game) || !game.is_master() || !game.is_started() || #typeof(d.unit_id) != 'Int' ||
		#typeof(d.turn) != 'Int' || d.turn <= 1 || game.get_turn() != d.turn || !game.um.has_unit(d.unit_id)) { return 'Colony upkeep requires the current offline host'; }
	const unit = game.um.get_unit(d.unit_id); const tile = unit.get_tile();
	const previous = game.get(key(unit));
	if ((#is_defined(previous) && previous.turn == d.turn) || tile.x != d.from_x || tile.y != d.from_y) { return 'Colony order is stale'; }
	const order = plan(game,unit);
	if (order == null || order.found != d.found || (!order.found && (order.x != d.x || order.y != d.y || order.direction != d.direction))) { return 'Colony order changed'; }
};
return {
	configure:(game) => {
		let issued = {};
		const schedule = () => {
			if (!game.is_master() || !offline(game) || game.get_turn() <= 1) { return; }
			for (unit of game.um.get_units_of_type('ColonyPod')) {
				const key = #to_string(unit.id); if (#is_defined(issued[key])) { continue; }
				const order = plan(game,unit); if (order == null) { continue; }
				const tile = unit.get_tile();
				order.unit_id = unit.id + 0; order.turn = game.get_turn() + 0; order.from_x = tile.x + 0; order.from_y = tile.y + 0;
				issued[key] = true; game.event('computer_colony_action',order);
			}
		};
		game.on('turn',(e) => { issued = {}; schedule(); });
		// Native unit production runs after base_turn; a newly completed pod
		// receives its first order in the same year as its population charge.
		game.on('event_result',(e) => { if (e.name == 'process_base_production' && e.success) { schedule(); } });
	},
	validate:validate,
	resolve:(e) => {
		if (!e.data.found) { return movement.resolve(step(e,e.game.um.get_unit(e.data.unit_id))); }
	},
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const unit = e.game.um.get_unit(e.data.unit_id);
		const marker = key(unit); const prior = e.game.get(marker);
		const receipt = {}; receipt.previous = prior; receipt.marker = marker;
		if (e.data.found) {
			receipt.founding = e.game.found_base(unit.id,unit.owner,(base) => { return #include('colony').choose_citizen(e.game,base); });
			if (#is_defined(prior)) { e.game.unset(marker); }
		} else {
			const args = step(e,unit); args.resolved = e.resolved;
			receipt.move = movement.apply(args);
			e.game.set(marker,{turn:e.data.turn + 0,heading:#clone(e.data.direction)});
		}
		return receipt;
	},
	rollback:(e) => {
		const r = e.applied;
		const restore = () => {
			if (#is_defined(r.previous)) { e.game.set(r.marker,r.previous); } else { e.game.unset(r.marker); }
		};
		if (e.data.found) { e.game.rollback_found_base(r.founding); restore(); return; }
		const current = e.game.get(r.marker);
		if (!#is_defined(current) || current.turn != e.data.turn || current.heading != e.data.direction) { throw Error('Colony move receipt is stale'); }
		const args = step(e,e.game.um.get_unit(e.data.unit_id)); args.applied = r.move;
		movement.rollback(args,restore);
	},
};
