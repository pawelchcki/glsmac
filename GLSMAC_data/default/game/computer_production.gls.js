// Bounded opening support for offline computer participants. Frozen all-player
// traces observe the resulting Formers projects, not a general AI algorithm.
const offline = (game) => {
	const local = game.get_settings().local;
	return local.network_role == 'none' && ((local.game_mode == 'single' && local.network_type == 'none') ||
		(local.game_mode == 'multi' && local.network_type == 'hotseat'));
};
const key = (player_id) => { return 'computer_production_turn_' + #to_string(player_id); };
const choice = (player, id) => {
	for (entry of player.get_production_choices()) { if (entry.id == id) { return entry; } }
	return null;
};
const opening_capital = (game, player, has_contact, guard) => {
	const turn = game.get_turn();
	if (turn != 2 && turn != 3) { return null; }
	for (city of game.get_bm().get_bases()) {
		if (city.get_owner().id != player.id || !city.has_facility('HEADQUARTERS') || #sizeof(city.get_production_queue()) != 0) { continue; }
		const project = city.get_production().choice_id;
		if ((turn == 2 && project != 'SCOUT_PATROL') || (turn == 3 && project != 'COLONY_POD')) { continue; }
		const decision = #js_call('game/ai-controller','capitalProject', {schema:1, faction:player.get_faction().id,
			difficulty:player.get_difficulty_level(), turn:turn, project:project, guard:guard, contact:has_contact});
		let target = decision.choice;
		if (target == project) { continue; }
		if (target == 'SYNTHMETAL_SENTINELS' || target == 'SCOUT_ROVER') {
			const military = #include('opening_garrison')(player);
			if (military == null) { continue; }
			target = military.id;
		}
		if (target == 'RECYCLING_TANKS' && city.has_facility(target)) { continue; }
		if (choice(player,target) == null && target == 'RECYCLING_TANKS') {
			const catalog = game.get('facility_catalog');
			if (#typeof(catalog) == 'Array') {
				for (facility of catalog) {
					if (facility.id == target && (facility.technology < 0 || game.technologies.has_tech(facility.technology, player.id + 1))) {
						const result = {add_choice:true,rule:{choice:target,facility:true}}; result.base = city; return result;
					}
				}
			}
		}
		if (choice(player,target) != null) {
			const result = {add_choice:false, rule:{choice:target}}; result.base = city; return result;
		}
	}
	return null;
};
const proposal = (game, player) => {
	if (player.type != 'computer' || !offline(game) || game.get('technologies_initialized') != true) { return null; }
	const rules = game.get('starting_unit_rules'); const technologies = game.get('technology_rules');
	if (!#is_defined(rules) || !#is_defined(technologies)) { return null; }
	// The contact-only opening switches Scout to Colony Pod after mineral
	// production. A Vendetta garrison retains the Scout queue at its capital.
	let has_contact = false; let guard = false;
	if (#is_defined(game.diplomacy)) {
		for (peer of game.get_players()) {
			if (peer.id != player.id && peer.id < 7 && player.id < 7) {
				const input = game.diplomacy.policy_input(peer.id, player.id);
				if ((input.status / 8) % 2 == 1) { has_contact = true; }
				if ((input.status / 16) % 2 == 1 || (input.strategy / 16) % 2 == 1) { guard = true; }
			}
		}
	}
	if (!player.get_faction().is_naval) {
		const opening = opening_capital(game,player,has_contact,guard);
		if (opening != null) { return opening; }
		if (guard) { return null; }
	}
	if (player.get_faction().id == 'MORGANITES' && game.get_turn() > 3) {
		const armor = #include('opening_garrison')(player);
		if (armor != null) {
			const unit = choice(player,armor.id);
			for (city of game.get_bm().get_bases()) {
				if (city.get_owner().id != player.id || !city.has_facility('HEADQUARTERS') || city.get_production().choice_id != 'COLONY_POD' ||
					#sizeof(city.get_production_queue()) != 0 || #sizeof(city.get_tile().get_units()) != 0) { continue; }
				for (defender of game.get_um().get_units_of_type(unit.unit_id)) {
					if (defender.owner == player.id) {
						const result = {add_choice:false,rule:{choice:armor.id}}; result.base = city; return result;
					}
				}
			}
		}
	}
	if (player.get_faction().is_naval == true && choice(player,'WORKSHOP_3') != null) {
		for (city of game.get_bm().get_bases()) {
			if (city.get_owner().id == player.id && city.has_facility('HEADQUARTERS') &&
				city.get_production().choice_id == 'SCOUT_PATROL' && city.get_production().minerals <= 10) {
				for (unit of city.get_tile().get_units()) {
					if (unit.owner == player.id && unit.def == 'ScoutPatrol') {
						const result = {add_choice:false,rule:{choice:'WORKSHOP_3'}}; result.base = city; return result;
					}
				}
			}
		}
	}
	let former = null;
	for (rule of rules) { if (rule.id == 'Formers') { former = rule; } }
	if (former == null || former.prerequisite == 'Disable') { return null; }
	let available = former.prerequisite == 'None';
	for (definition of technologies) {
		if (definition.token == former.prerequisite && game.technologies.has_tech(definition.id, player.id + 1)) { available = true; }
	}
	if (!available) { return null; }
	const existing = choice(player, former.choice);
	if (existing != null && (existing.type != 'unit' || existing.unit_id != 'Formers')) { return null; }
	// A ready unit anywhere in the empire or an existing project suffices. The
	// policy does not replace a human choice or flood every city with Formers.
	let selected = null;
	for (base of game.get_bm().get_bases()) {
		if (base.get_owner().id == player.id) {
			const production = base.get_production(); const project = choice(player, production.choice_id);
			if (project != null && project.type == 'unit' && project.unit_id == 'Formers') { return null; }
			// Computer switch-loss behavior above the uncharged opening range,
			// other project categories, sea bases and growth decisions are gaps.
			if (player.get_faction().id == 'UNIVERSITY' && base.get_tile().is_land && base.has_facility('HEADQUARTERS') &&
				production.choice_id == 'RECYCLING_TANKS' && production.minerals <= 13 && #sizeof(base.get_production_queue()) == 0) {
				if (selected == null || base.id < selected.id) { selected = base; }
			}
			const later_support = game.get_turn() > 3 && base.has_facility('HEADQUARTERS') &&
				(player.get_faction().id == 'HIVE' || player.get_faction().id == 'PEACEKEEPERS') && production.minerals <= 25;
			if (base.get_tile().is_land && base.get_size() == 1 && !base.has_facility('SKUNKWORKS') &&
				production.minerals >= 0 && (production.minerals <= 10 || later_support) && project != null && project.type == 'unit' &&
				project.unit_id == 'ColonyPod' && project.population_cost >= base.get_size()) {
				if (selected == null || base.id < selected.id) { selected = base; }
			}
		}
	}
	if (selected == null) { return null; }
	for (unit of game.get_um().get_units_of_type('Formers')) {
		if (unit.owner == player.id) { return null; }
	}
	const result = {add_choice: existing == null}; result.base = selected; result.rule = former; return result;
};
return {
	offline: offline, key: key, proposal: proposal,
	configure: (game) => {
		// bases registers its start listener first. Register after its production
		// and growth callbacks so selecting a project never erases this turn's
		// credited income by stamping the current native processing epoch early.
		game.on('start', (start) => {
			const enqueue = (player) => {
				if (player.type == 'computer' && (#typeof(player.is_alive) != 'Callable' || player.is_alive())) {
					game.event('computer_base_production',{player_id:player.id + 0,turn_id:game.get_turn() + 0});
				}
			};
			game.on('enemy_turn', (phase) => {
				if (phase.slot > 0 && game.is_master() && offline(game) && game.get_turn() > 1 && game.get('technologies_initialized') == true) {
					enqueue(game.get_player(phase.slot - 1));
				}
			});
			game.on('turn', (turn) => {
				if (turn.factions_processed != true && game.is_master() && offline(game) && game.get_turn() > 1 && game.get('technologies_initialized') == true) {
					for (player of game.get_players()) { enqueue(player); }
				}
			});
		});
	},
};
