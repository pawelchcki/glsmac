const governor = #include('../base_governor');
const prepare = (e) => {
	const d = e.data;
	if (d.turn != e.game.get_turn() || !e.game.is_started() || e.game.is_turn_complete(e.caller)) { throw Error('Governor turn is closed'); }
	if (#typeof(d.bases) != 'Array' || #sizeof(d.bases) == 0) { throw Error('Select at least one base'); }
	const result = []; const seen = {};
	for (expected of d.bases) {
		let base = null;
		for (city of e.game.get_bm().get_bases()) { if (city.id == expected.id && city.get_owner().id == e.caller) { base = city; break; } }
		const key = #to_string(expected.id);
		if (base == null || #is_defined(seen[key]) || governor.snapshot(base) != expected) { throw Error('Governor base selection changed'); }
		seen[key] = true;
		const decision = #js_call('game/base-management', 'govern', {schema: 1, flags: expected.flags,
			options: expected.options, action: d.action, value: d.value, classic: e.game.get_settings().global.rules.get_classic_governors()});
		let project = '';
		if (decision.choice != '' && decision.choice != expected.production.choice_id) {
			for (choice of base.get_production_choices(false)) {
				if (choice.id == decision.choice) { base.get_production_switch_loss(choice.id); project = choice.id; break; }
			}
		}
		const step = {before: expected, flags: decision.flags, options: decision.options, choice: project}; step.base = base;
		result :+ step;
	}
	return result;
};
const restore = (e, steps) => {
	for (let i = #sizeof(steps); i > 0; i--) {
		const step = steps[i - 1];
		if (step.choice != '') { step.base.restore_production(step.before.production, ''); }
		step.base.set_governor(e.caller, e.data.turn, step.before.flags, step.before.options);
	}
};
return {
	validate: (e) => {
		try { prepare(e); } catch { : (err) => { return err.reason; } }
	},
	apply: (e) => {
		const steps = prepare(e); const applied = [];
		try {
			for (step of steps) {
				step.base.set_governor(e.caller, e.data.turn, step.flags, step.options);
				applied :+ step;
				if (step.choice != '') { step.base.select_production(step.choice,true); }
				step.after = governor.snapshot(step.base);
			}
		} catch { : (err) => { restore(e, applied); throw Error(err.reason); } }
		return applied;
	},
	rollback: (e) => {
		for (step of e.applied) { if (governor.snapshot(step.base) != step.after) { throw Error('Governor receipt is stale'); } }
		restore(e, e.applied);
	},
};
