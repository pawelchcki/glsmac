const starvation = #include('../base_starvation');
return {

	validate: (e) => {
		if (#is_defined(e.game.victory)) {
			const ending = e.game.victory.view();
			if (ending.kind != '' && !ending.continued) { return ending.kind == 'transcendence' ? 'Ascent to Transcendence completed' : 'Acknowledge the game ending'; }
		} else if (#include('../transcendence').winner(e.game) != null) { return 'Ascent to Transcendence completed'; }
		if (#typeof(e.game.get) == 'Callable' && e.game.get('eliminated_' + #to_string(e.caller)) == true) { return 'Faction eliminated'; }
		if (#include('../combat_encounter').pending(e.game) != null) { return 'Finish the pending encounter'; }
		if (e.caller != 0) {
			return 'Only host can advance turn';
		}
		if (#include('../probe_operations').pending(e.game) != null) { return 'Acknowledge the Operations Director report'; }
		if (starvation.pending(e.game)) { return 'Confirm pending starvation before advancing turn'; }
		for (player of e.game.get_players()) {
			if (e.game.has_pending_actions(player.id)) { return 'Wait for accepted unit actions to finish'; }
		}
		const current_turn = e.game.get_turn();
		// FirstTurn initializes the native counter before dispatching turn one.
		if (e.data.turn_id != current_turn + 1 && !(current_turn == 1 && e.data.turn_id == 1)) {
			return 'Turn id is not next in sequence';
		}
		if (e.data.turn_id != 1) {
			for (player of e.game.get_players()) {
				if (!e.game.is_turn_complete(player.id)) {
					return 'Can\'t advance turn because player ' + #to_string(player.id) + ' did not complete it';
				}
			}
		}
	},

	apply: (e) => {
		if (starvation.pending(e.game)) { throw Error('Confirm pending starvation before advancing turn'); }
		e.game.advance_turn(e.data.turn_id);
		if (e.data.turn_id == 1 && #typeof(e.game.get_stock_scenario) == 'Callable') {
			const stock = e.game.get_stock_scenario();
			if (stock != '') { #include('../world/stock_scenario').start(e.game,stock); }
		}
		if (#typeof(e.game.get_stock_scenario) == 'Callable') {
			if (e.data.turn_id > 1) { #include('../world/stock_scenario').upkeep(e.game); }
			#include('../replay').capture(e.game);
		}
	},

	rollback: (e) => {
		#print('TODO: ADVANCE TURN ROLLBACK');
	},

};
