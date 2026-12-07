const orders = #include('../unit_orders');
const validate = (e) => {
	if (e.caller != 0 || !#include('../computer_production').offline(e.game) || !e.game.is_started() || e.game.get_turn() != e.data.turn) { return 'Edit Unit Home needs the current offline host'; }
	const unit = orders.resolve(e.game, e.data);
	if (unit == null || unit.planet_owned || unit.get_tile().is_locked() || e.data.previous != unit.get_home_base_id()) { return 'Edit Unit Home selection changed'; }
	if (#typeof(e.data.base_id) != 'Int' || e.data.base_id < 0) { return 'Invalid home identity'; }
	if (e.data.base_id > 0) {
		for (city of e.game.get_bm().get_bases()) { if (city.id == e.data.base_id && city.get_owner().id == unit.owner) { return; } }
		return 'Home must be a city owned by this unit';
	}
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
		if (unit == null || unit != e.applied.unit || unit.owner != e.applied.owner || e.data.turn != e.game.get_turn()) { throw Error('Edit Unit Home receipt is stale'); }
		if (e.applied.token != 0) { unit.rollback_terraform_home(e.applied.token); }
	},
};
