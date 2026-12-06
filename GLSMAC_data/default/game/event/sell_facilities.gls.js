// One selection and one confirmed balance cover every participating base.
// Individual sale receipts unwind in reverse treasury order if any sale fails.
const local = #include('manage_facility');
const prepare = (e) => {
	const d = e.data; const rows = [];
	const owner = #include('../energy_income').resolve(e.game, e.caller);
	if (owner == null || owner.get_energy_state().credits != d.balance) { throw Error('Treasury changed'); }
	let total = 0;
	for (base of e.game.get_bm().get_bases()) {
		if (base.get_owner().id == e.caller && base.has_facility(d.id) && base.last_facility_sale != d.turn) {
			const installed = base.get_facilities(true); const price = installed[d.id].refund;
			const step = {caller:e.caller}; step.game = e.game;
			step.data = {base_id:base.id + 0, id:d.id, action:'sell', turn:d.turn, sale_turn:base.last_facility_sale,
				present:true, balance:d.balance, refund:price};
			const error = local.validate(step); if (#is_defined(error)) { throw Error(error); }
			step.data.balance = d.balance + total; total += price; rows :+ step;
		}
	}
	const ids = []; for (row of rows) { ids :+ (row.data.base_id + 0); }
	if (#sizeof(ids) == 0 || ids != d.ids || total != d.total) { throw Error('Facility selection changed'); }
	return rows;
};
const undo = (rows) => {
	const tokens = []; let owner = null;
	for (let i = #sizeof(rows); i > 0; i--) {
		const step = rows[i - 1]; const data = step.data; const game = step.game;
		let city = null;
		for (candidate of game.get_bm().get_bases()) { if (candidate.id == data.base_id) { city = candidate; break; } }
		if (city == null || city != step.applied.base || city.get_owner().id != step.caller || city.get_tile().is_locked() ||
			game.get_turn() != data.turn || game.is_turn_complete(step.caller) || city.last_facility_sale != data.turn ||
			city.has_facility(data.id) || city.get_production().choice_id == data.id) { throw Error('Facility sale receipt is stale'); }
		if (step.applied.credit != null) { tokens :+ (step.applied.credit + 0); }
		owner = city.get_owner();
	}
	if (#sizeof(tokens) > 0) { owner.validate_energy_rollback_sequence(tokens); }
	for (let j = #sizeof(rows); j > 0; j--) { local.rollback(rows[j - 1]); }
};
return {
	validate: (e) => { try { prepare(e); } catch { : (err) => { return err.reason; } } },
	apply: (e) => {
		const steps = prepare(e); const applied = [];
		try { for (step of steps) { step.applied = local.apply(step); applied :+ step; } }
		catch { : (err) => { undo(applied); throw Error(err.reason); } }
		return applied;
	},
	rollback: (e) => { undo(e.applied); },
};
