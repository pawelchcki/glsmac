return {
	validate: (e) => {
		const quote = e.game.victory.quote(e.caller);
		if (!quote.available || e.data.cost != quote.cost || e.data.turn != e.game.get_turn()) { return 'Energy market proposal is stale'; }
	},
	apply: (e) => {
		const token = e.game.victory.invest(e.caller, e.data.turn, e.data.cost);
		return {token:token, deadline:e.game.victory.market(e.caller).deadline};
	},
	rollback: (e) => { e.game.victory.refund(e.caller, e.data.turn, e.applied.deadline, e.applied.token); },
};
