const validate = (e) => {
	const base = e.data.base;
	if (base.get_owner().id != e.caller || e.data.turn_id != e.game.get_turn() || e.game.is_turn_complete(e.caller)) { return 'Production queue owner or turn changed'; }
	if (#typeof(e.data.queue) != 'Array' || #sizeof(e.data.queue) > 8 || e.data.previous != base.get_production_queue()) { return 'Production queue changed'; }
	const choices = base.get_production_choices(false);
	const active = #is_defined(e.data.active) ? e.data.active : base.get_production().choice_id;
	if (#is_defined(e.data.active) && active != base.get_production().choice_id && !#include('../scenario').allowed(e.game,active)) { return 'Colony Pods are restricted in this scenario'; }
	if (#is_defined(e.data.active) && active != base.get_production().choice_id) {
		try { base.get_production_switch_loss(active); } catch { : (err) => { return err.reason; } }
	}
	const facilities = {};
	for (id of e.data.queue) {
		if (!#include('../scenario').allowed(e.game,id)) { return 'Colony Pods are restricted in this scenario'; }
		let available = false;
		for (choice of choices) {
			if (id == choice.id) {
				if (choice.type == 'facility') {
					if (#is_defined(facilities[id]) || base.has_facility(choice.facility_id) || active == id) { return 'Facility is already built or scheduled'; }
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
		const base = e.data.base; const before = base.get_production();
		const governor = base.get_governor(); const turn = e.data.turn_id;
		base.set_production_queue(e.caller, turn, e.data.previous, e.data.queue);
		try {
			if (#is_defined(e.data.active) && e.data.active != before.choice_id) { base.select_production(e.data.active); }
			if (governor.flags >= 128) { base.set_governor(e.caller, turn, governor.flags % 128, governor.options - governor.options % 2); }
		} catch { : (err) => { base.restore_production(before, ''); throw Error(err.reason); } }
		return {before:before, after:base.get_production(), governor:governor, after_governor:base.get_governor()};
	},
	rollback: (e) => {
		const base = e.data.base; const r = e.applied;
		if (base.get_production() != r.after || base.get_governor() != r.after_governor) { throw Error('Stale queue change'); }
		base.restore_production(r.before, '');
		base.set_governor(e.caller, e.data.turn_id, r.governor.flags, r.governor.options);
	},
};
