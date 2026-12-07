return {
	validate: (e) => { return e.game.diplomacy.validate_edit(e.caller, e.data); },
	apply: (e) => { return e.game.diplomacy.apply_edit(e.caller, e.data); },
	rollback: (e) => { e.game.diplomacy.rollback(e.applied); },
};
