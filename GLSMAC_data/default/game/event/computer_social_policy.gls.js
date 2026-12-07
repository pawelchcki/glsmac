const resolve = #include('../energy_income').resolve;
const offline = #include('../computer_production').offline;
const proposal = (game, player) => {
	if (player == null || player.type != 'computer' || (#typeof(player.is_alive) == 'Callable' && !player.is_alive())) { return null; }
	const faction = player.get_faction();
	if (!#is_defined(faction) || faction.id != 'MORGANITES') { return null; }
	const state = player.get_social_state();
	if (state.agenda != [1, 1] || !state.available[1][1] || state.pending_models[1] != 0) { return null; }
	const models = state.pending_models; models[1] = 1;
	const plan = {models: models, allocation: state.allocation};
	if (#is_defined(player.validate_social_policy(plan.models, plan.allocation, game.get_turn()))) { return null; }
	return plan;
};
const validate = (e) => {
	if (e.caller != 0 || !e.game.is_started() || !offline(e.game) || #typeof(e.data.player_id) != 'Int' ||
		#typeof(e.data.turn) != 'Int' || e.data.turn != e.game.get_turn()) { return 'Invalid computer social policy request'; }
	if (proposal(e.game, resolve(e.game, e.data.player_id)) == null) { return 'Computer social policy is unavailable'; }
};
return {
	proposal: proposal,
	validate: validate,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const player = resolve(e.game, e.data.player_id);
		const plan = proposal(e.game, player);
		return player.apply_social_policy(plan.models, plan.allocation, e.data.turn);
	},
	rollback: (e) => { resolve(e.game, e.data.player_id).rollback_social_policy(e.applied); },
	configure: (game) => {
		const select = () => {
			if (!game.is_master() || !offline(game) || game.get('technologies_initialized') != true) { return; }
			for (player of game.get_players()) {
				if (proposal(game, player) != null) { game.event('computer_social_policy', {player_id: player.id, turn: game.get_turn()}); }
			}
		};
		game.on('turn', (e) => { select(); });
		game.on('event_result', (e) => {
			if (e.success && (e.name == 'advance_research' || e.name == 'grant_technology')) { select(); }
		});
	},
};
