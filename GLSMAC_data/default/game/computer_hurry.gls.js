// Only the second-turn Morgan and Spartan military commitments are traced.
// Their 7- and 1-credit bids yielded 2 and 0 whole minerals respectively.
// Interpolate reduced bids at two minerals per seven credits. Other projects,
// factions and turns have no calibrated automatic spending policy.
const opening_garrison = #include('opening_garrison');
return (game, player) => {
	if (game.get_turn() != 2 || player.type != 'computer') { return null; }
	const credits = player.get_energy_state().credits;
	if (credits <= 0) { return null; }
	const project = opening_garrison(player);
	if (project == null) { return null; }
	for (base of game.get_bm().get_bases()) {
		if (base.get_owner().id == player.id && base.has_facility('HEADQUARTERS')) {
			const before = base.get_production();
			const missing = project.cost - before.minerals;
			if (before.choice_id == project.id && missing > 0) {
				const remaining_cost = (#min(2,missing) * 7 + 1) / 2;
				const debit = #min(credits,#min(project.budget,remaining_cost));
				const after = #clone(before); after.minerals = before.minerals + (debit * 2 / 7);
				const plan = {before:before,after:after,debit:debit,credits:credits}; plan.base = base;
				return plan;
			}
		}
	}
	return null;
};
