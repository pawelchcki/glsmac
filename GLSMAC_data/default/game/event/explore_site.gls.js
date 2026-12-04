const orders = #include('../unit_orders');
const rover_available = (game,tile) => {
	return tile.is_land && game.um.has_unit_definition('UnityRover') && !#include('../scenario').restricted(game,512);
};
const choices = (unit) => {
	const tile = unit.get_tile(); const result = [];
	if (tile.features.unity_pod) { result :+ 'pod'; }
	if (tile.features.monolith) {
		if (unit.health < 1.0) { result :+ 'repair'; }
		if (!unit.monolith_upgrade && unit.morale < 6) { result :+ 'upgrade'; }
	}
	return result;
};
const validate = (e, computer_upkeep) => {
	const unit = orders.resolve(e.game, e.data);
	if (unit == null || unit.owner != e.caller || !e.game.is_started() || (computer_upkeep != true && e.game.is_turn_complete(e.caller)) ||
		e.data.turn != e.game.get_turn() || unit.health <= 0.0) { return 'Site visitor is unavailable'; }
	const tile = unit.get_tile();
	if (tile.is_locked() || e.data.x != tile.x || e.data.y != tile.y) { return 'Site visitor has moved'; }
	for (choice of choices(unit)) { if (choice == e.data.choice) { return; } }
	return 'Site encounter is unavailable';
};
const handler = {
	choices: choices, validate: (e) => { return validate(e,false); },
	resolve: (e) => {
		if (e.data.choice != 'pod') { return {}; }
		const candidates = []; const rewards = ['survey'];
		const rules = e.game.get('technology_rules');
		if (#is_defined(rules)) {
			for (tech of rules) {
				if (e.game.technologies.available(tech.id, e.caller + 1, true) &&
					!#is_defined(e.game.validate_technology_grant(e.caller,tech.id,(0 - 1)))) { candidates :+ tech.id + 0; }
			}
		}
		if (#sizeof(candidates) > 0) { rewards :+ 'research'; }
		if (e.game.get_player(e.caller).get_energy_state().initialized) { rewards :+ 'energy'; }
		if (rover_available(e.game,e.game.tm.get_tile(e.data.x,e.data.y))) { rewards :+ 'rover'; }
		// The captures establish no Pod reward weights. Draw among the outcomes
		// applicable to this expedition and broadcast the host's resolved award.
		const reward_index = e.game.random.get_int(0,#sizeof(rewards)-1);
		const kind = rewards[reward_index] + '';
		if (kind == 'research') {
			const index = e.game.random.get_int(0,#sizeof(candidates)-1); return {kind:kind,discovery:candidates[index] + 0};
		}
		if (kind == 'energy') { return {kind:kind,credits:25 * e.game.random.get_int(1,4)}; }
		return {kind:kind};
	},
	apply: (e, computer_upkeep) => {
		const error = validate(e,computer_upkeep); if (#is_defined(error)) { throw Error(error); }
		const unit = orders.resolve(e.game, e.data);
		if (e.data.choice != 'pod') { return {monolith: unit.use_monolith(e.data.choice == 'upgrade')}; }
		const tile = unit.get_tile(); const tm = e.game.get_tm();
		const features = #clone(tile.features); features.unity_pod = false;
		const receipt = {terrain: tm.apply_terrain([{x: tile.x, y: tile.y, features: features}], []), research: null, energy: null, survey: null};
		try {
			if (e.resolved.kind == 'research') {
				receipt.research = e.game.grant_technology(e.caller,e.resolved.discovery,(0 - 1));
			} else if (e.resolved.kind == 'energy') {
				const player = e.game.get_player(e.caller);
				receipt.energy = player.change_energy(e.resolved.credits,player.get_energy_state().credits,e.data.turn);
			} else if (e.resolved.kind == 'rover') {
				if (!rover_available(e.game,tile)) { throw Error('Vehicle recovery is unavailable'); }
				const rover = e.game.um.spawn_unit({def:'UnityRover',owner:unit.get_owner(),tile:tile,morale:1,health:1.0});
				receipt.rover = rover.id + 0;
			} else if (e.resolved.kind == 'survey') {
				const width = tm.get_map_width(); const height = tm.get_map_height();
				const previous = e.game.get_known_tiles(e.caller,false); const learned = #clone(previous); let seen = {};
				for (i of previous) { const key = #to_string(i); seen[key] = true; }
				for (let dy = (0-4); dy <= 4; dy++) {
					const y = tile.y + dy; if (y < 0 || y >= height) { continue; }
					for (let dx = (0-4); dx <= 4; dx++) {
						if ((dx + dy) % 2 != 0 || #max(dx,0-dx) + #max(dy,0-dy) > 6) { continue; }
						const x = ((tile.x + dx) % width + width) % width;
						const index = y * (width / 2) + x / 2; const key = #to_string(index);
						if (!#is_defined(seen[key])) { seen[key] = true; learned :+ index + 0; }
					}
				}
				e.game.replace_shared_tiles(e.caller,previous,learned);
				receipt.survey = {before:previous,after:e.game.get_known_tiles(e.caller,false)};
			} else { throw Error('Unknown Unity Pod reward'); }
		} catch { : (failure) => {
			tm.rollback_terrain(receipt.terrain); throw Error(failure.reason);
		} }
		return receipt;
	},
	rollback: (e) => {
		if (#is_defined(e.applied.monolith)) {
			const unit = orders.resolve(e.game, e.data);
			if (unit == null || unit.owner != e.caller) { throw Error('Monolith visitor retired'); }
			unit.undo_monolith(e.applied.monolith);
		} else {
			const tm = e.game.get_tm();
			tm.validate_terrain_rollback(e.applied.terrain);
			if (#is_defined(e.applied.rover)) {
				if (!e.game.um.has_unit(e.applied.rover)) { throw Error('Recovered rover retired'); }
				const rover = e.game.um.get_unit(e.applied.rover);
				if (e.game.get_turn() != e.data.turn || rover.def != 'UnityRover' || rover.owner != e.caller ||
					rover.get_tile() != tm.get_tile(e.data.x,e.data.y) || rover.health != 1.0 || rover.morale != 1 ||
					rover.moved_this_turn || rover.movement != rover.get_def().movement_per_turn ||
					rover.get_home_base_id() != 0 || rover.get_order() != 'NO_ORDERS') { throw Error('Recovered rover has changed'); }
				e.game.um.despawn_unit(rover);
			}
			if (e.applied.research != null) { e.game.rollback_research(e.applied.research); }
			if (e.applied.energy != null) { e.game.get_player(e.caller).rollback_energy(e.applied.energy); }
			if (e.applied.survey != null) { e.game.replace_shared_tiles(e.caller,e.applied.survey.after,e.applied.survey.before); }
			tm.rollback_terrain(e.applied.terrain);
		}
	},
};
handler.visit_computer_pod = (game,unit) => {
	const tile = unit.get_tile();
	const e = {caller:unit.owner + 0,data:{unit_id:unit.id + 0,x:tile.x + 0,y:tile.y + 0,turn:game.get_turn(),choice:'pod'}};
	e.game = game;
	const error = validate(e,true); if (#is_defined(error)) { return; }
	e.resolved = handler.resolve(e); handler.apply(e,true);
};
return handler;
