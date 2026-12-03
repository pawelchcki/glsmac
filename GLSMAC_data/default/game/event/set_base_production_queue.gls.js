const validate = (e) => {
	const base = e.data.base;
	if (base.get_owner().id != e.caller || e.data.turn_id != e.game.get_turn()) { return 'Production queue owner or turn changed'; }
	if (#typeof(e.data.queue) != 'Array' || #sizeof(e.data.queue) > 8 || e.data.previous != base.get_production_queue()) { return 'Production queue changed'; }
	const choices = base.get_production_choices(false);
	const facilities = {};
	for (id of e.data.queue) {
		let available = false;
		for (choice of choices) {
			if (id == choice.id) {
				if (choice.type == 'facility') {
					if (#is_defined(facilities[id]) || base.has_facility(choice.facility_id) || base.get_production().choice_id == id) { return 'Facility is already built or scheduled'; }
					facilities[id] = true;
				}
				available = true;
			}
		}
		if (!available) { return 'Waiting project is unavailable'; }
	}
};
return {
	validate: validate,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		e.data.base.set_production_queue(e.caller, e.data.turn_id, e.data.previous, e.data.queue);
	},
	rollback: (e) => { e.data.base.set_production_queue(e.caller, e.data.turn_id, e.data.queue, e.data.previous); },
};
