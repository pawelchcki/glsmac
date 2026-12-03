return {
	publish: (e, receipt) => {
		const id = e.data.player_id;
		if (#is_defined(receipt.discovered)) {
			let catalog = null;
			try {
				const definitions = e.game.get('technology_rules'); const discovered = receipt.discovered + 0;
				const entry = definitions[discovered];
				const workshop = #include('workshop');
				const result = workshop.discovery(e.game, e.game.get_player(id), entry.token);
				catalog = result.catalog;
				receipt.catalog = catalog;
				receipt.notice = {player_id: id + 0, technology: entry.name + '', slots: result.proposal};
			} catch { : (err) => {
				if (catalog != null) { #include('workshop').undo(e.game, e.game.get_player(id), catalog); }
				e.game.rollback_research(receipt); throw Error(err.reason);
			} }
		}
		return receipt;
	},
	rollback: (e) => {
		if (#is_defined(e.applied.catalog)) {
			if (!e.game.is_research_receipt_current(e.applied)) { throw Error('Research receipt is stale'); }
			#include('workshop').undo(e.game, e.game.get_player(e.data.player_id), e.applied.catalog);
		}
		e.game.rollback_research(e.applied);
	},
};
