return {
	validate: (e) => {
		if (e.caller != 0) { return 'Only the host can advance research'; }
		for (field of ['player_id', 'turn_id', 'target_id', 'income', 'requirement']) {
			if (#typeof(e.data[field]) != 'Int') { return 'Invalid research plan'; }
		}
		return e.game.validate_research_advance(e.data.player_id, e.data.turn_id, e.data.target_id, e.data.income, e.data.requirement);
	},
	apply: (e) => { return e.game.advance_research(e.data.player_id, e.data.turn_id, e.data.target_id, e.data.income, e.data.requirement); },
	rollback: (e) => { e.game.rollback_research(e.applied); },
};
