// Local rival budgets settle during the owner's upkeep. Network turns retain
// their common collection boundary after every participant completes the turn.
const allocation = #include('./base_energy_allocation');
const resolve = (game, id) => {
	for (player of game.get_players()) { if (player.id == id) { return player; } }
	return null;
};
const owner_turn = (game, year) => { return #typeof(year) == 'Int' ? year : game.get_turn(); };
const income = (game, owner, year) => {
	let total = 0;
	for (base of game.get_bm().get_bases()) {
		if (base.get_owner().id == owner) {
			const intake = base.get_intake(); const consumption = base.get_consumption();
			const economy = allocation.get(base, intake.ENERGY - consumption.ENERGY,owner_turn(game,year),true).economy;
			// Debt, bankruptcy and forced sales are not invented here. Existing
			// positive economy generation funds the real finite native treasury.
			const earned = #max(0, economy.value + economy.bonus);
			if (earned > 9223372036854775807 - total) { throw Error('Energy income overflow'); }
			total += earned;
		}
	}
	return total;
};
const maintenance = (game, owner, year) => {
	// At the opening settlement only the budget is surveyed. The first debit
	// appears during the following round of upkeep in both recorded controls.
	if (owner_turn(game,year) < 2) { return 0; }
	let fee = 0;
	for (base of game.get_bm().get_bases()) {
		if (base.get_owner().id == owner && #typeof(base.get_facilities) == 'Callable') {
			for (facility of base.get_facilities(true)) {
				if (#typeof(facility.maintenance) == 'Int') {
					if (facility.maintenance > 9223372036854775807 - fee) { throw Error('Facility maintenance overflow'); }
					fee += facility.maintenance;
				}
			}
		}
	}
	return fee;
};
const ordered_budget = (game) => {
	return #typeof(game.get) == 'Callable' && game.get('rival_budget_enabled') == true &&
		game.get_settings().local.game_mode == 'single' && #include('computer_production').offline(game);
};
const plan = (game) => {
	const result = [];
	// A world without cities generates no budget. This also keeps the ordinary
	// unit-only turn controller independent of a city economy implementation.
	if (#sizeof(game.get_bm().get_bases()) == 0) { return result; }
	const turn = game.get_turn();
	const defer_rivals = ordered_budget(game);
	for (player of game.get_players()) {
		if (#typeof(player.is_alive) == 'Callable' && !player.is_alive()) { continue; }
		if (defer_rivals && player.type == 'computer') { continue; }
		if (!game.is_turn_complete(player.id)) { throw Error('Energy collection requires every completed turn'); }
		const state = player.get_energy_state();
		if (state.last_income_turn > turn) { throw Error('Energy ledger belongs to a future turn'); }
		if (state.last_income_turn < turn) {
			const amount = income(game, player.id);
			if (amount > 9223372036854775807 - state.credits) { throw Error('Energy treasury overflow'); }
			result :+ {player_id: player.id + 0, turn_id: turn + 0, income: amount + 0, expected_balance: state.credits + 0};
		}
	}
	return result;
};
return {
	configure: (game) => {
		game.set('rival_budget_enabled',true);
		game.on('rival_budget',(phase) => {
			if (!game.is_master() || !ordered_budget(game) || #sizeof(game.get_bm().get_bases()) == 0) { return; }
			const player = game.get_player(phase.slot - 1); const ledger = player.get_energy_state();
			if (ledger.last_income_turn > game.get_turn()) { throw Error('Energy ledger belongs to a future turn'); }
			if (ledger.last_income_turn < game.get_turn()) {
				game.event('credit_energy_income',{player_id:player.id + 0,turn_id:game.get_turn(),budget_year:phase.turn + 0,
					income:income(game,player.id,phase.turn),expected_balance:ledger.credits + 0});
			}
		});
		const collect = (id) => {
			if (!game.is_master() || #sizeof(game.get_players()) != 7 || !#include('computer_production').offline(game)) { return; }
			const player = game.get_player(id); const turn = game.get_turn();
			const ledger = player.get_energy_state();
			if (player.type == 'human' && ledger.initialized && ledger.last_income_turn < turn) {
				game.event('credit_energy_income',{player_id:id + 0,turn_id:turn,income:income(game,id),
					expected_balance:ledger.credits + 0,local_upkeep:true});
			}
		};
		// At planetfall the human's first income follows creation of the
		// capital's first citizen. Rivals still have only their source grants.
		game.on('event_result',(e) => {
			if (e.success && e.name == 'add_base_pop' && e.data.landing == true && game.get_turn() == 1 && game.get_hotseat_handoff() == null) {
				collect(0);
			}
		});
		game.on('turn',(e) => {
			if (e.factions_processed == true && game.get_hotseat_handoff() == null) { collect(0); }
		});
		game.on('local_seat_upkeep',(e) => { collect(e.owner); });
	},
	ordered_budget:ordered_budget, resolve: resolve, income: income, maintenance: maintenance, plan: plan,
	enqueue: (game) => {
		// Compute every owner's complete plan before publishing any event.
		const rows = plan(game);
		for (row of rows) { game.event('credit_energy_income', row); }
	},
};
