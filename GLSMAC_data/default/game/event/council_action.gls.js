const interrupted = (e) => {
	return (e.data.action == 'open' || e.data.action == 'summon' || e.data.action == 'incoming') &&
		#is_defined(e.game.diplomacy) && e.game.diplomacy.view(e.caller).sunspots == true;
};
return {
	validate: (e) => {
		const d = e.data;
		if (#typeof(d.turn) != 'Int' || #typeof(d.revision) != 'Int' || #typeof(d.action) != 'String' || #typeof(d.value) != 'Int') { return 'Invalid Council command'; }
		if (interrupted(e)) { return 'Sunspot activity has interrupted long-range communications'; }
		return e.game.council.validate(e.caller, d.turn, d.revision, d.action, d.value);
	},
	apply: (e) => {
		const d = e.data;
		if (interrupted(e)) { throw Error('Sunspot activity has interrupted long-range communications'); }
		return e.game.council.apply(e.caller, d.turn, d.revision, d.action, d.value);
	},
	rollback: (e) => { e.game.council.rollback(e.applied); },
};
