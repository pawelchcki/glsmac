const validate = (e) => {
	const base = e.data.base; const player = base.get_owner();
	if (e.caller != player.id || !e.game.is_started() || e.game.is_turn_complete(e.caller) || e.data.turn_id != e.game.get_turn()) {
		return 'Hurry requires an unfinished turn at an owned city';
	}
	const quote = base.workshop_hurry_quote();
	if (quote == null || quote != e.data.expected) { return 'Hurry quote has changed'; }
	if (quote.paid == true) { return 'Only one payment per base per turn'; }
	if (#is_defined(e.data.payment)) {
		if (#typeof(e.data.payment) != 'Int' || e.data.payment < 0) { return 'Invalid partial payment'; }
	} else if (quote.credits < quote.cost) { return 'Insufficient energy credits'; }
};
return {
	validate: validate,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const base = e.data.base; const player = base.get_owner(); const quote = e.data.expected;
		const payment = #is_defined(e.data.payment) ? #min(e.data.payment, #min(quote.credits, quote.cost)) : quote.cost;
		if (payment == 0) { return null; }
		const before = base.get_production(); const funded = #clone(before);
		funded.minerals = funded.minerals + base.hurry_minerals(payment, quote.cost, quote.minerals);
		funded.last_hurry_turn = e.data.turn_id + 0;
		const debit = player.change_energy(0 - payment, quote.credits, e.data.turn_id);
		try { base.restore_production(funded, ''); }
		catch { : (err) => { player.rollback_energy(debit); throw Error(err.reason); } }
		return {before: before, funded: funded, debit: debit};
	},
	rollback: (e) => {
		if (e.applied == null) { return; }
		const base = e.data.base; const player = base.get_owner();
		if (base.get_production() != e.applied.funded) { throw Error('Funded city project changed'); }
		player.validate_energy_rollback(e.applied.debit);
		base.restore_production(e.applied.before, ''); player.rollback_energy(e.applied.debit);
	},
};
