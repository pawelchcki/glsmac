const orders = #include('../unit_orders');
const subversion = #include('../probe_subversion');
const offer = (e) => { return subversion.field(e.game,e.data.unit_id,e.data.target); };
const validate = (e) => {
	const error = orders.validate(e,true); if (#is_defined(error)) { return error; }
	const probe = orders.resolve(e.game,e.data);
	if (e.game.get_turn() != e.data.turn || probe.def != 'ProbeTeam' || !e.game.um.has_unit(e.data.target)) { return 'Probe encounter has expired'; }
	const state = offer(e);
	if (state == null || state.donor != e.data.owner || state.price != e.data.cost) { return 'Subversion quote is unavailable'; }
	return subversion.validate(e.game,state);
};
return {validate:validate,
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const state = offer(e); const receipt = {}; receipt.state = state;
		subversion.apply(e.game,state,receipt); return receipt;
	},
	rollback:(e) => { subversion.undo(e.game,e.applied.state,e.applied); },
};
