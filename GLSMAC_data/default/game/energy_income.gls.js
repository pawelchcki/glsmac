// Declared application funding policy for real paid terraforming. The existing
// base allocation supplies economy income; original opening treasury, deficits
// and collection timing remain separate unverified contracts.
const allocation = #include('./base_energy_allocation');
const resolve = (game, id) => {
	for (player of game.get_players()) { if (player.id == id) { return player; } }
	return null;
};
const income = (game, owner) => {
	let total = 0;
	for (base of game.get_bm().get_bases()) {
		if (base.get_owner().id == owner) {
			const intake = base.get_intake(); const consumption = base.get_consumption();
			const economy = allocation.get(base, intake.ENERGY - consumption.ENERGY,game.get_turn(),true).economy;
			// Debt, bankruptcy and forced sales are not invented here. Existing
			// positive economy generation funds the real finite native treasury.
			const earned = #max(0, economy.value + economy.bonus);
			if (earned > 9223372036854775807 - total) { throw Error('Energy income overflow'); }
			total += earned;
		}
	}
	return total;
};
const maintenance = (game, owner) => {
	// At the opening settlement only the budget is surveyed. The first debit
	// appears during the following round of upkeep in both recorded controls.
	if (game.get_turn() < 2) { return 0; }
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
const plan = (game) => {
	const result = [];
	// A world without cities generates no budget. This also keeps the ordinary
	// unit-only turn controller independent of a city economy implementation.
	if (#sizeof(game.get_bm().get_bases()) == 0) { return result; }
	const turn = game.get_turn();
	for (player of game.get_players()) {
		if (#typeof(player.is_alive) == 'Callable' && !player.is_alive()) { continue; }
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
	resolve: resolve, income: income, maintenance: maintenance, plan: plan,
	enqueue: (game) => {
		// Compute every owner's complete plan before publishing any event.
		const rows = plan(game);
		for (row of rows) { game.event('credit_energy_income', row); }
	},
};
