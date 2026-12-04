const opening_garrison = #include('opening_garrison');
return (game, player, budget_year) => {
	const year = #typeof(budget_year) == 'Int' ? budget_year : game.get_turn();
	if (year < 2 || player.type != 'computer') { return null; }
	const credits = player.get_energy_state().credits;
	if (credits <= 0) { return null; }
	// The first Peacekeeper Former finishes one mineral ahead of ordinary
	// capital production. Use a single affordable partial workshop payment
	// at three quarters complete; the original spending cause is unobserved.
	if (player.get_faction().id == 'PEACEKEEPERS') {
		for (base of game.get_bm().get_bases()) {
			if (base.get_owner().id != player.id || !base.has_facility('HEADQUARTERS')) { continue; }
			const before = base.get_production();
			if (before.choice_id != 'FORMERS' || #sizeof(base.get_production_queue()) > 0) { continue; }
			const quote = base.workshop_hurry_quote();
			if (quote == null || quote.paid || before.minerals != 3 * quote.minerals) { continue; }
			const debit = (quote.cost + quote.minerals - 1) / quote.minerals;
			if (debit > credits) { continue; }
			const after = #clone(before); after.minerals = before.minerals + base.hurry_minerals(debit,quote.cost,quote.minerals);
			const plan = {before:before,after:after,debit:debit,credits:credits}; plan.base = base; return plan;
		}
		return null;
	}
	const project = opening_garrison(player);
	if (project == null) { return null; }
	for (base of game.get_bm().get_bases()) {
		if (base.get_owner().id == player.id && base.has_facility('HEADQUARTERS')) {
			const before = base.get_production();
			const missing = project.cost - before.minerals;
			// The following owner upkeep retools the opening Colony Pod to this
			// military design. Budget its bid before the completed-year income.
			const retool = year == 2 && before.choice_id == 'COLONY_POD' && before.minerals <= 10 && #sizeof(base.get_production_queue()) == 0;
			if ((before.choice_id == project.id || retool) && missing > 0) {
				const bid = #js_call('game/ai-controller','garrisonBid',{turn:year,missing:missing,
					budget:project.budget,credits:credits});
				const after = #clone(before); after.minerals = before.minerals + bid.minerals;
				const plan = {before:before,after:after,debit:bid.debit,credits:credits}; plan.base = base;
				return plan;
			}
		}
	}
	return null;
};
