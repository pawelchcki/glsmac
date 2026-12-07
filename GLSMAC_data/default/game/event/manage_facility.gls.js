const resolve = (e) => {
	for (base of e.game.get_bm().get_bases()) { if (base.id == e.data.base_id) { return base; } }
	return null;
};
const validate = (e) => {
	const d = e.data; const base = resolve(e);
	if (base == null || !e.game.is_started() || d.turn != e.game.get_turn() || #typeof(d.id) != 'String' ||
		#typeof(d.present) != 'Bool' || base.has_facility(d.id) != d.present || base.last_facility_sale != d.sale_turn) { return 'Facility selection has changed'; }
	if (d.action == 'edit') {
		if (e.caller != 0 || !#include('../computer_production').offline(e.game)) { return 'Facility editor requires the offline host'; }
		if (!d.present && base.get_production().choice_id == d.id) { return 'Facility is already in production'; }
	} else if (d.action == 'sell') {
		if (!d.present || base.get_owner().id != e.caller || e.game.is_turn_complete(e.caller)) { return 'Only the current owner may recycle an installed facility'; }
		if (d.sale_turn == d.turn) { return 'Only one facility can be recycled per base per turn'; }
		const installed = base.get_facilities(true); const facility = installed[d.id];
		if (facility.project == true) { return 'Secret projects cannot be recycled'; }
		if (d.refund != facility.refund || d.balance != base.get_owner().get_energy_state().credits) { return 'Facility refund changed'; }
	} else { return 'Unknown facility action'; }
};
return {
	validate: validate,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const base = resolve(e); const d = e.data; const player = base.get_owner();
		let credit = null; const edit = d.action == 'edit';
		if (!edit && d.refund > 0) { credit = player.change_energy(d.refund, d.balance, d.turn); }
		try { base.change_facility(e.caller, d.turn, d.id, !d.present, edit, edit ? d.sale_turn : d.turn); }
		catch { : (err) => { if (credit != null) { player.rollback_energy(credit); } throw Error(err.reason); } }
		const result = {credit: credit}; result.base = base; return result;
	},
	rollback: (e) => {
		const d = e.data; const base = resolve(e);
		const edit = d.action == 'edit';
		if (base == null || base != e.applied.base || base.has_facility(d.id) == d.present ||
			base.last_facility_sale != (edit ? d.sale_turn : d.turn)) { throw Error('Facility receipt is stale'); }
		const player = base.get_owner(); const credit = e.applied.credit;
		if (credit != null) { player.validate_energy_rollback(credit); }
		base.change_facility(e.caller, d.turn, d.id, d.present, edit, d.sale_turn);
		if (credit != null) { player.rollback_energy(credit); }
	},
};
