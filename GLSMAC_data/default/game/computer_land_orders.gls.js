const work = #include('terraforming');
const move = #include('event/move_unit');
const cost = #include('movement_cost');
const offline = #include('computer_production').offline;
const armored_patrol = (unit) => {
	const name = unit.get_def().name;
	return name == 'Synthmetal Sentinels' || name == 'Synthmetal Garrison';
};
const garrison = (game,unit) => {
	const base = unit.get_tile().get_base();
	if (base == null || base.get_owner().id != unit.owner) { return false; }
	for (peer of game.get_players()) {
		if (peer.id != unit.owner && peer.is_alive() && (game.get_relationship(unit.owner,peer.id) / 16) % 2 == 1) { return true; }
	}
	if (armored_patrol(unit)) {
		// In the arid census the defender stayed home while its Scout
		// explored. After the Scout disappeared, one Sentinel patrolled
		// and its replacement remained in the capital.
		for (patrol of game.get_um().get_units()) {
			if (patrol.owner == unit.owner && patrol.id != unit.id &&
				(patrol.def == 'ScoutPatrol' || (armored_patrol(patrol) && patrol.get_tile().get_base() == null))) { return true; }
		}
		return false;
	}
	if (unit.get_production_home() != 0 && unit.def != 'ScoutPatrol') { return true; }
	return false;
};
const choose = (game,unit) => {
	const src = unit.get_tile(); const tm = game.get_tm();
	if (unit.needs_orders() && game.get_turn() == 2) {
		const campaign = #include('world/dogpile_orders').choose(game,unit);
		if (campaign != null) { return campaign; }
	}
	const definition = unit.get_def();
	const worker = definition.can_terraform;
	const scout = unit.def == 'ScoutPatrol' || unit.def == 'ScoutRover' || definition.name == 'Scout Rover';
	const sentinel = armored_patrol(unit);
	if ((!worker && !scout && !sentinel) || !unit.needs_orders() || src.is_water) { return null; }
	if (!worker && garrison(game,unit)) { return {hold:true}; }
	const neighbors = tm.get_terrain_state(src.x,src.y).neighbors;
	let desired = 'E';
	if (worker) {
		const defense = #include('computer_former')(game,unit);
		if (defense != null) { return defense; }
		const flags = tm.get_terraforming(src.x,src.y);
		if (src.get_base() == null) {
			const action = #js_call('game/ai-land-orders','formerWork',{road:flags.road,farm:flags.farm,forest:flags.forest,
				mine:flags.mine,solar:flags.solar,industrial:game.get_player(unit.owner).get_faction().id == 'HIVE'});
			if (action != '' && !#is_defined(work.eligible(game,unit,action)) && !work.needs_confirmation(game,unit,action)) {
				return {work:action};
			}
		}
		const northeast = neighbors.NE;
		desired = northeast != null && tm.get_terraforming(northeast.x,northeast.y).farm ? 'NE' : 'N';
	} else if (sentinel) {
		desired = 'N';
	} else {
		let home = null;
		for (city of game.get_bm().get_bases()) {
			if (city.get_owner().id == unit.owner && city.has_facility('HEADQUARTERS')) { home = city.get_tile(); break; }
		}
		if (home == null) { return null; }
		// A patrol departing a newly acquired city begins a sweep there as well.
		const base = src.get_base();
		if (base != null && base.get_owner().id == unit.owner) { home = src; }
		desired = #js_call('game/ai-land-orders','patrolHeading',{x:src.x,y:src.y,homeX:home.x,homeY:home.y,width:tm.get_map_width()});
	}
	let best = null; let best_score = (0 - 1);
	for (direction of [desired,'SE','NE','E','N','S','NW','SW','W']) {
		const edge = neighbors[direction];
		if (edge != null) {
			const tile = tm.get_tile(edge.x,edge.y);
			// A settler or garrison occupies its own tile. Exploration avoids
			// crowding occupied destinations and seeks nearby Unity Pods.
			if (tile.get_base() == null && #sizeof(tile.get_units()) == 0 && !#is_defined(move.validate_at(game,unit,src,tile))) {
				let score = direction == desired ? 1 : 0;
				if (!worker && tile.features.unity_pod) { score = score + 2; }
				if (score > best_score) { best_score = score; best = tile; }
			}
		}
	}
	if (best == null) { return null; }
	const step = {}; step.tile = best; return step;
};
const execute = (game,unit) => {
	const decision = choose(game,unit); if (decision == null) { return null; }
	if (#is_defined(decision.stop)) { unit.movement = 0.0; unit.moved_this_turn = true; return null; }
	if (#is_defined(decision.hold)) {
		unit.set_order('HOLD'); unit.movement = 0.0; unit.moved_this_turn = true; return null;
	}
	if (#is_defined(decision.work)) { work.start(game,unit,decision.work); return null; }
	const e = {data:{}}; e.game = game; e.data.unit = unit; e.data.tile = decision.tile;
	const price = cost.evaluate(e);
	const remaining = price.road_rate > 0 ? #to_float(#max(0,#round(unit.movement * #to_float(price.road_rate)) - 1)) / #to_float(price.road_rate) :
		#max(0.0,unit.movement - price.total_cost);
	if (!move.resolve(e).is_movement_successful) { unit.movement = remaining; unit.moved_this_turn = true; return null; }
	decision.remaining = remaining; return decision;
};
return {
	choose:choose,
	configure:(game) => {
		game.get_um().on('unit_turn_ready',(e) => {
			const unit = e.unit;
			#include('world/dogpile_orders').hold_garrison(game,unit);
			if (game.get_active_faction_slot() > 0 && unit.owner < 7 && game.get_player(unit.owner).type == 'computer' &&
				unit.get_order() == 'HOLD' && armored_patrol(unit) && unit.get_tile().get_base() != null) {
				if (garrison(game,unit)) { unit.movement = 0.0; unit.moved_this_turn = true; }
				else { unit.set_order('NO_ORDERS'); }
			}
		});
		game.get_um().on('computer_land_order',(e) => { return execute(game,e.unit); });
		game.get_um().on('computer_pod_arrival',(e) => {
			if (game.is_master() && offline(game) && game.get_player(e.unit.owner).type == 'computer') {
				#include('event/explore_site').visit_computer_pod(game,e.unit);
			}
		});
	},
};
