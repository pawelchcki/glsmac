const resolve = #include('../energy_income').resolve;
const validate = (e) => {
	if (#typeof(e.caller) != 'Int' || !e.game.is_started()) { return 'Social Engineering requires a live player'; }
	if (#include('../scenario').restricted(e.game,16384)) { return 'Social Engineering is restricted in this scenario'; }
	const player = resolve(e.game, e.caller);
	if (player == null || #typeof(e.data.turn) != 'Int' || e.data.turn != e.game.get_turn() ||
		e.data.turn < 1 || e.game.is_turn_complete(e.caller)) { return 'Social Engineering turn is closed'; }
	if (#typeof(e.data.models) != 'Array' || #sizeof(e.data.models) != 4 ||
		#typeof(e.data.allocation) != 'Array' || #sizeof(e.data.allocation) != 3) { return 'Invalid social policy'; }
	for (model of e.data.models) { if (#typeof(model) != 'Int' || model < 0 || model > 3) { return 'Invalid social model'; } }
	for (rate of e.data.allocation) { if (#typeof(rate) != 'Int' || rate < 0 || rate > 100 || rate % 10 != 0) { return 'Invalid energy allocation'; } }
	return player.validate_social_policy(e.data.models, e.data.allocation, e.data.turn);
};
return {
	validate: validate,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		return resolve(e.game, e.caller).apply_social_policy(e.data.models, e.data.allocation, e.data.turn);
	},
	rollback: (e) => { resolve(e.game, e.caller).rollback_social_policy(e.applied); },
};
