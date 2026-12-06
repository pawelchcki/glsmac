const goodwill = (e) => {
	const input = e.game.diplomacy.policy_input(e.caller, e.data.peer);
	return #js_call('game/diplomacy', 'policy', input).accept_goodwill;
};
return {
	validate: (e) => {
		const d = e.data;
		if (#typeof(d.peer) != 'Int' || d.peer < 0 || d.peer > 6 || d.peer == e.caller || #typeof(e.caller) != 'Int' || e.caller < 0 || e.caller > 6 || #typeof(d.action) != 'String' || #typeof(d.revision) != 'Int') { return 'Invalid diplomacy command'; }
		return e.game.diplomacy.validate(e.caller, d.peer, d.action, d.revision, goodwill(e));
	},
	apply: (e) => {
		const d = e.data;
		return e.game.diplomacy.apply(e.caller, d.peer, d.action, d.revision, goodwill(e));
	},
	rollback: (e) => { e.game.diplomacy.rollback(e.applied); },
};
