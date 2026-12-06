return {
	// Two net minerals generated one credit in the paired first-city save.
	income:(surplus) => { return #max(0,surplus) / 2; },
	// Verified Stockpile Energy formula with optional Planetary Energy Grid (+25%).
	income_with_grid:(surplus, has_energy_grid) => {
		return TracedRules.economy.stockpile_energy({
			mineral_surplus: surplus,
			prior_economy: 0,
			queued: true,
			was_queued: true,
			energy_grid: has_energy_grid == true ? 1 : 0,
		});
	},
	traced_economy:(opts) => { return TracedRules.economy.stockpile_energy(opts); },
	last:(game,base) => {
		if (base.get_production().choice_id != 'STOCKPILE_ENERGY') { return 0; }
		const payment = game.get('stockpile_income_' + #to_string(base.id));
		if (#typeof(payment) != 'Array' || payment[0] != game.get_turn() || payment[2] != base.get_owner().id) { return 0; }
		return payment[1];
	},
};
