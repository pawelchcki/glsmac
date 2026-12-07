const orders = #include('../unit_orders');
const passengers = (ship) => {
	const result = [];
	for (unit of ship.get_tile().get_units()) {
		if (unit.boarded == true && unit.carrier == ship.vehicle_slot && unit.owner == ship.owner) { result :+ unit; }
	}
	return result;
};
const validate = (e) => {
	const error = orders.validate(e,false); if (#is_defined(error)) { return error; }
	if (#sizeof(passengers(orders.resolve(e.game,e.data))) == 0) { return 'Transport has no boarded units'; }
};
return {
	validate:validate,
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const ship = orders.resolve(e.game,e.data); const units = passengers(ship);
		const receipt = {turn:e.game.get_turn(), x:ship.get_tile().x + 0, y:ship.get_tile().y + 0};
		receipt.ship = ship; receipt.units = [];
		for (unit of units) {
			unit.set_order('NO_ORDERS');
			const row = {id:unit.id + 0}; row.identity = unit;
			row.after = orders.order_state(e.game,e.game.um.get_unit(row.id));
			receipt.units :+ row;
		}
		return receipt;
	},
	rollback:(e) => {
		const r = e.applied; const ship = orders.resolve(e.game,e.data);
		if (ship == null || ship != r.ship || ship.get_tile().x != r.x || ship.get_tile().y != r.y ||
			e.game.get_turn() != r.turn || ship.cargo_count + #sizeof(r.units) > ship.cargo_capacity) { throw Error('Transport changed'); }
		const live = [];
		for (row of r.units) {
			if (!e.game.um.has_unit(row.id)) { throw Error('Passenger removed'); }
			const unit = e.game.um.get_unit(row.id);
			if (unit != row.identity || orders.order_state(e.game,unit) != row.after) { throw Error('Passenger changed'); }
			live :+ unit;
		}
		for (unit of live) { unit.set_order('SENTRY'); unit.restore_cargo(ship.vehicle_slot,true); }
	},
};
