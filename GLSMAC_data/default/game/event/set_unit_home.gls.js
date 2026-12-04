const orders = #include('../unit_orders');
const validate = (e) => {
	const error = orders.validate(e, false);
	if (#is_defined(error)) { return error; }
	const unit = orders.resolve(e.game, e.data);
	const base = unit.get_tile().get_base();
	if (base == null || base.id != e.data.base_id || base.get_owner().id != unit.owner) { return 'Set Home Base requires an owned city under the unit'; }
	if (e.data.turn != e.game.get_turn() || e.data.previous != unit.get_home_base_id()) { return 'Set Home Base selection changed'; }
};
return {
	validate: validate,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const unit = orders.resolve(e.game, e.data);
		const receipt = {token:unit.set_terraform_home(e.data.base_id),owner:unit.owner + 0}; receipt.unit = unit;
		return receipt;
	},
	rollback: (e) => {
		const unit = orders.resolve(e.game, e.data);
		if (unit == null || unit != e.applied.unit || unit.owner != e.caller || e.data.turn != e.game.get_turn()) { throw Error('Set Home Base receipt is stale'); }
		if (e.applied.token != 0) { unit.rollback_terraform_home(e.applied.token); }
	},
};
