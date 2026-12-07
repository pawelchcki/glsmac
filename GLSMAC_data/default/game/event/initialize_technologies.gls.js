const workshop = #include('../workshop');
return {
	validate: (e) => {
		if (#typeof(e.caller) != 'Int' || e.caller != 0) { return 'Only host can initialize technologies'; }
		// FirstTurn sets the native counter to one before queued world events
		// drain. The initialization request still precedes that turn's effects.
		if (e.game.get_turn() > 1 || e.game.get('technologies_initialized') == true) { return 'Technologies may initialize only once during startup'; }
		try { e.game.technologies.validate_replacement(e.data.rows); }
		catch { : (error) => { return error.reason; } }
	},
	apply: (e) => {
		const previous = [];
		for (let id = 0; id < 89; id++) { previous :+ e.game.technologies.get(id); }
		e.game.technologies.replace(e.data.rows);
		e.game.set('technologies_initialized', true);
		const catalogs = [];
		if (#is_defined(e.game.get('workshop_rules'))) {
			try {
				for (player of e.game.get_players()) {
					const receipt = workshop.initialize(e.game, player);
					catalogs :+ {owner: player.id + 0, receipt: receipt};
				}
			} catch { : (err) => {
				for (item of catalogs) { workshop.undo(e.game, e.game.get_player(item.owner), item.receipt); }
				e.game.technologies.replace(previous); e.game.set('technologies_initialized', false);
				throw Error(err.reason);
			} }
		}
		return {previous: previous, catalogs: catalogs};
	},
	rollback: (e) => {
		for (item of e.applied.catalogs) { workshop.undo(e.game, e.game.get_player(item.owner), item.receipt); }
		e.game.technologies.replace(e.applied.previous);
		e.game.set('technologies_initialized', false);
	},
};
