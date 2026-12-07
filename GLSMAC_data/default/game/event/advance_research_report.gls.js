return {
	validate: (e) => {
		const d = e.data;
		if (#typeof(d.technology_id) != 'Int' || #typeof(d.stage) != 'Int' || #typeof(d.destination) != 'Int') { return 'Invalid research acknowledgement'; }
		return e.game.validate_research_report(e.caller,d.technology_id,d.stage,d.destination);
	},
	apply: (e) => { const d = e.data; return e.game.advance_research_report(e.caller,d.technology_id,d.stage,d.destination); },
	rollback: (e) => { e.game.rollback_research(e.applied); },
};
