const resolve = #include('../base_starvation').resolve;
const validate = (e) => {
	const d = e.data;
	if (d.turn != e.game.get_turn() || e.game.is_turn_complete(e.caller)) { return 'Delivery order expired'; }
	const city = resolve(e.game,d.base_id);
	if (city == null || city.get_owner().id != e.caller || city.delivery_base() != d.previous) { return 'Delivery route changed'; }
	if (d.destination != 0) {
		const target = resolve(e.game,d.destination);
		if (target == null || target == city || target.get_owner().id != e.caller) { return 'Select an owned destination base'; }
	}
};
return {
	validate:validate,
	apply:(e) => { const reason = validate(e); if (#is_defined(reason)) { throw Error(reason); }
		const d = e.data; resolve(e.game,d.base_id).set_delivery_base(d.previous,d.destination); },
	rollback:(e) => { const d = e.data; resolve(e.game,d.base_id).set_delivery_base(d.destination,d.previous); },
};
