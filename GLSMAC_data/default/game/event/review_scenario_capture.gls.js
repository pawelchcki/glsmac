const stock = #include('../world/stock_scenario');
return {
	validate:(e) => {
		if (e.data.turn != e.game.get_turn() || stock.capture_review_city(e.game,e.caller) == null) { return 'No pending Conquer capture report'; }
	},
	apply:(e) => {
		const city = stock.capture_review_city(e.game,e.caller);
		if (city == null) { throw Error('Capture report expired'); }
		const receipt = {}; receipt.city = city; receipt.before = stock.retool(city,'FORMERS');
		return receipt;
	},
	rollback:(e) => {
		if (e.game.get_turn() != e.data.turn || e.applied.city.get_production().choice_id != 'FORMERS') { throw Error('Capture report expired'); }
		e.applied.city.restore_production(e.applied.before,'');
	},
};
