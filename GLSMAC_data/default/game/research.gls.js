// Initial directed science income. The host plans timing; the native ledger
// owns duplicate protection and rollback. Peers apply transmitted scalars.
const policy = #include('research_policy');
const energy = #include('base_energy_allocation');
// Explicit stock-difficulty opening observations. This lookup establishes no
// cause, AI policy, later acquisition timing or arbitrary faction modifiers.
const first_credit_turn = {Citizen: 5, Specialist: 5, Talent: 2, Librarian: 2, Thinker: 2, Transcend: 2};
const base_income = (base, owner_turn) => {
	const intake = base.get_intake(); const consumption = base.get_consumption();
	const allocation = energy.get(base, intake.ENERGY - consumption.ENERGY,owner_turn);
	const labs = allocation.labs.value + allocation.labs.bonus;
	const owner = base.get_owner();
	const faction = #is_defined(owner.get_faction) ? owner.get_faction() : {};
	const bonus = #is_defined(faction.research_per_base) ? faction.research_per_base : 0;
	return (labs > 0 ? labs : 0) + bonus;
};
const income = (game, player_id) => {
	let total = 0;
	for (base of game.get_bm().get_bases()) {
		if (base.get_owner().id == player_id) {
			total += base_income(base,game.get_turn() - 1);
		}
	}
	return total;
};
return {
	income: income, base_income: base_income,
	discovery_percent: (document) => {
		const rows = document.rows('RULES');
		if (#sizeof(rows) < 8 || #sizeof(rows[7]) < 1) { throw Error('Missing discovery rate'); }
		const text = #trim(rows[7][0]); const rate = #to_int(text);
		if (#to_string(rate) != text || rate < 0 || rate > 200) { throw Error('Unsupported discovery percentage'); }
		return rate;
	},
	configure: (game) => {
		// Choose the next configured free advance from the committed table,
		// so it can use a prerequisite granted by the preceding command.
		game.on('event_result', (e) => {
			if (!game.is_master() || e.name != 'grant_technology' || !e.success || game.get_turn() != 2 ||
				!#is_defined(e.data.free_remaining) || e.data.free_remaining < 1) { return; }
			const player = game.get_player(e.data.player_id);
			const target = policy.select(game, player, game.get_research_state(player.id));
			if (target >= 0 && target < 88) {
				game.event('grant_technology', {player_id:player.id + 0,target_id:target,free_remaining:e.data.free_remaining - 1});
			}
		});
		const process = (player) => {
			if (#typeof(player.is_alive) == 'Callable' && !player.is_alive()) { return; }
			const turn = game.get_turn();
			const blind = game.get_settings().global.rules.get_blind_research();
			const rules = game.get('research_rules');
			const difficulty = player.get_difficulty_level(); const first = first_credit_turn[difficulty];
			const state = game.get_research_state(player.id);
			if (#is_defined(rules) && game.get('technologies_initialized') == true) {
				const computer = player.type == 'computer';
				const faction = player.get_faction().id; const profile = rules.profiles[faction];
				const opening_grant = turn == 2 && #is_defined(profile) && profile.free > 0;
				const automatic = blind || computer || opening_grant;
				const target = automatic && state.target_id < 0 ? policy.select(game, player, state) : state.target_id;
				if (opening_grant && target >= 0 && target < 88) {
					game.event('grant_technology', {player_id: player.id + 0, target_id: target + 0, free_remaining: #min(profile.free, 88) - 1});
				} else {
					const ready = computer ? turn >= 3 : (#is_defined(first) && turn >= first);
					if (target >= 0 && (state.target_id >= 0 || ready)) {
						let gain = ready ? income(game, player.id) : 0;
						if (computer && gain > 0) {
							gain = #js_call('game/ai-controller','labIncome',{baseLabs:gain,stored:game.get_research_science(player.id).accumulated,
								rating:player.get_social_state().ratings[10],turn:turn,faction:faction});
						}
						if (state.target_id >= 0 || gain > 0) {
							game.event('advance_research', {player_id: player.id + 0, turn_id: turn + 0,
								target_id: target + 0, income: gain + 0, requirement: policy.cost(game, player, target)});
						}
					}
				}
			} else if (!blind && #is_defined(first) && state.target_id >= 0) {
				game.event('credit_research_income', {player_id: player.id + 0, turn_id: turn + 0, income: turn >= first ? income(game, player.id) + 0 : 0});
			}
		};
		const round_upkeep = (player) => {
			const deferred = player.type == 'human' && #typeof(game.get_hotseat_handoff) == 'Callable' && game.get_hotseat_handoff() != null;
			if (!deferred) { process(player); }
		};
		game.on('local_seat_upkeep', (e) => { if (game.is_master()) { process(game.get_player(e.owner)); } });
		game.on('faction_upkeep', (e) => {
			if (game.is_master() && e.slot > 0) {
				const player = game.get_player(e.slot - 1);
				if (player.type != 'computer') { round_upkeep(player); }
			}
		});
		game.on('rival_research', (e) => {
			if (game.is_master()) { process(game.get_player(e.slot - 1)); }
		});
		game.on('turn', (e) => {
			if (game.is_master() && e.factions_processed != true) {
				for (player of game.get_players()) { round_upkeep(player); }
			}
		});
	},
};
