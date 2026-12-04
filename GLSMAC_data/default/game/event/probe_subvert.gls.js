const orders = #include('../unit_orders');
const validate = (e) => {
	const error = orders.validate(e,true); if (#is_defined(error)) { return error; }
	const probe = orders.resolve(e.game,e.data);
	if (e.game.get_turn() != e.data.turn || probe.def != 'ProbeTeam' || !e.game.um.has_unit(e.data.target)) { return 'Probe encounter has expired'; }
	const target = e.game.um.get_unit(e.data.target); const tile = target.get_tile();
	if (target.owner != e.data.owner || target.owner == probe.owner || target.owner >= 7 || tile.is_locked() ||
		tile.get_base() != null || #sizeof(tile.get_units()) != 1 || !probe.get_tile().is_adjactent_to(tile)) { return 'Choose an adjacent isolated field unit'; }
	const cost = target.field_subversion_cost + 0;
	if (cost != e.data.cost || e.game.get_player(probe.owner).get_energy_state().credits < cost) { return 'Subversion quote is unavailable'; }
};
return {validate:validate,
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		return orders.resolve(e.game,e.data).capture_target(e.data.target,false);
	},
	rollback:(e) => { orders.resolve(e.game,e.data).undo_capture(e.applied); },
};
