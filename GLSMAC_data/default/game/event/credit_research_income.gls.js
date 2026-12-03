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
		if (#is_defined(receipt.discovered)) {
			let catalog = null;
			try {
				const definitions = e.game.get('technology_rules'); const discovered = receipt.discovered + 0;
				const entry = definitions[discovered];
				const workshop = #include('../workshop');
				const result = workshop.discovery(e.game, e.game.get_player(id), entry.token);
				catalog = result.catalog;
				receipt.catalog = catalog;
				receipt.notice = {player_id: id + 0, technology: entry.name + '', slots: result.proposal};
			} catch { : (err) => {
				if (catalog != null) { #include('../workshop').undo(e.game, e.game.get_player(id), catalog); }
				e.game.rollback_research(receipt); throw Error(err.reason);
			} }
		}
		return receipt;
	},
	rollback: (e) => {
		if (#is_defined(e.applied.catalog)) { #include('../workshop').undo(e.game, e.game.get_player(e.data.player_id), e.applied.catalog); }
		e.game.rollback_research(e.applied);
	},
};
