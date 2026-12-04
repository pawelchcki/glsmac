const probes = #include('../probe_operations');
const starvation = #include('../base_starvation');
return {

	validate: (e) => {
		if (#typeof(e.game.get) == 'Callable' && e.game.get('eliminated_' + #to_string(e.caller)) == true) { return 'Faction eliminated'; }
		if (#is_defined(e.game.victory)) {
			const ending = e.game.victory.view();
			if (ending.kind != '' && !ending.continued) { return ending.kind == 'transcendence' ? 'Ascent to Transcendence completed' : 'Acknowledge the game ending'; }
		} else if (#include('../transcendence').winner(e.game) != null) { return 'Ascent to Transcendence completed'; }
		if (#include('../combat_encounter').pending(e.game) != null) { return 'Finish the pending encounter'; }
		if (probes.pending(e.game) != null) { return 'Acknowledge the Operations Director report'; }
		if (starvation.pending(e.game)) { return 'Confirm pending starvation before completing turn'; }
		if (e.game.has_pending_actions(e.caller)) { return 'Wait for accepted unit actions to finish'; }
		if (e.game.is_turn_complete(e.caller)) {
			return 'Turn already completed by this player';
		}
	},

	apply: (e) => {
		if (starvation.pending(e.game)) { throw Error('Confirm pending starvation before completing turn'); }
		if (e.game.has_pending_actions(e.caller)) { throw Error('Wait for accepted unit actions to finish'); }
		if (#is_defined(e.game.council)) {
			const call = e.game.council.interrupt(e.caller);
			if (#is_defined(call) && e.game.diplomacy.view(e.caller).sunspots != true) {
				return e.game.council.apply(e.caller, e.game.get_turn(), call.revision, 'summon', call.incoming_convener);
			}
		}
		e.game.complete_turn(e.caller);
		if (e.game.is_master()) {
			let everybody_completed_turn = true;
			for (player of e.game.get_players()) {
				if (!e.game.is_turn_complete(player.id)) {
					everybody_completed_turn = false;
					break;
				}
			}
			if (everybody_completed_turn) {
				const mission = probes.rival(e.game);
				if (mission != null) { e.game.set('probe_operation', mission); return mission; }
				if (#include('../computer_combat').enqueue(e.game)) { return; }
				#include('../energy_income').enqueue(e.game);
				e.game.event('advance_turn', {
					turn_id: e.game.get_turn() + 1
				});
			}
		}

	},

	rollback: (e) => {
		if (#typeof(e.applied) == 'Int') { e.game.council.rollback(e.applied); }
		else {
			if (#typeof(e.applied) == 'Object' && probes.pending(e.game) == e.applied) { e.game.set('probe_operation',null); }
			e.game.uncomplete_turn(e.caller);
		}
	},

};
