return {
	validate: (e) => {
		if (#typeof(e.caller) != 'Int' || e.caller != 0) { return 'Only host can credit research income'; }
		for (field of ['player_id', 'turn_id', 'income']) {
			if (!#is_defined(e.data[field]) || #typeof(e.data[field]) != 'Int') { return 'Invalid research income plan'; }
		}
		return e.game.validate_research_credit(e.data.player_id, e.data.turn_id, e.data.income);
	},
	apply: (e) => {
		const id = e.data.player_id;
		const receipt = e.game.credit_research(id, e.data.turn_id, e.data.income);
		return #include('../workshop_research').publish(e, receipt);
	},
	rollback: (e) => {
		#include('../workshop_research').rollback(e);
	},
};
