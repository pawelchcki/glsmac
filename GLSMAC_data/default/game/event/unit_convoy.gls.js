const orders = #include('../unit_orders');
const crawler = #include('../crawler');
const validate_site = (e) => {
	const unit = orders.resolve(e.game, e.data);
	if (unit == null || unit.owner != e.caller || !unit.can_convoy) { return 'Convoy needs an owned Supply Crawler'; }
	const tile = unit.get_tile();
	if (unit.health <= 0.0 || unit.movement <= 0.0 || unit.get_order() != 'NO_ORDERS' || tile.get_base() != null || tile.is_locked()) { return 'Convoy needs an available crawler on a resource tile'; }
	if (e.data.turn != e.game.get_turn() || tile.x != e.data.x || tile.y != e.data.y) { return 'Convoy tile changed'; }
	if (#typeof(e.data.resource) != 'String' || crawler.resource_for('CONVOY_' + e.data.resource) == null) { return 'Unknown convoy resource'; }
	for (other of tile.get_units()) {
		if (crawler.resource_for(other.get_order()) != null) { return 'Tile already supplies a convoy'; }
	}
	const yields = tile.get_resources(e.game.get_player(unit.owner));
	if (yields[e.data.resource] <= 0) { return 'Tile produces none of the selected resource'; }
};
const validate = (e) => {
	const error = orders.validate(e, false);
	if (#is_defined(error)) { return error; }
	return validate_site(e);
};
const commit = (e) => {
	const error = validate_site(e); if (#is_defined(error)) { throw Error(error); }
	const unit = orders.resolve(e.game, e.data);
	const receipt = {movement: unit.movement + 0.0, moved: unit.moved_this_turn == true};
	receipt.unit = unit;
	unit.set_order('CONVOY_' + e.data.resource);
	unit.movement = 0.0; unit.moved_this_turn = true;
	return receipt;
};
return {
	validate: validate, validate_site: validate_site, commit: commit,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		return commit(e);
	},
	rollback: (e) => {
		const unit = orders.resolve(e.game, e.data);
		if (unit == null || unit != e.applied.unit || unit.owner != e.caller || e.data.turn != e.game.get_turn() || unit.get_order() != 'CONVOY_' + e.data.resource ||
			unit.get_tile().x != e.data.x || unit.get_tile().y != e.data.y || unit.movement != 0.0) { throw Error('Convoy receipt is stale'); }
		unit.set_order('NO_ORDERS'); unit.movement = e.applied.movement; unit.moved_this_turn = e.applied.moved;
	},
};
