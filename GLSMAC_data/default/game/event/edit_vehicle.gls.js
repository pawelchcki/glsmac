const orders = #include('../unit_orders');
const validate = (e) => {
	const d = e.data;
	if (e.caller != 0 || !e.game.is_started() || !#include('../computer_production').offline(e.game) || d.turn != e.game.get_turn()) { return 'Vehicle editor requires the current single-player turn'; }
	const unit = orders.resolve(e.game,d);
	if (unit == null || unit.planet_owned || unit.get_tile().is_locked() || unit.get_tile().x != d.x || unit.get_tile().y != d.y ||
		unit.get_editor_data() != d.before || #typeof(d.after) != 'Object') { return 'Vehicle edit has expired'; }
	for (key of ['damage','moves','lurking','flags','morale','owner']) {
		if (#typeof(d.after[key]) != 'Int' || d.after[key] < 0 || d.after[key] > 32767) { return 'Invalid vehicle field'; }
	}
	if (d.after.flags > 127 || d.after.morale > 6) { return 'Invalid vehicle attributes'; }
};
return {
	validate:validate,
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const unit = orders.resolve(e.game,e.data);
		const receipt = {token:unit.edit_vehicle(e.data.after)}; receipt.unit = unit; return receipt;
	},
	rollback:(e) => {
		const unit = orders.resolve(e.game,e.data);
		if (unit == null || unit != e.applied.unit || e.game.get_turn() != e.data.turn) { throw Error('Vehicle edit has expired'); }
		unit.undo_edit_vehicle(e.applied.token);
	},
};
