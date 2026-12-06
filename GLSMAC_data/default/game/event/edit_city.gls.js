const validate = (e) => {
	const d = e.data;
	if (e.caller != 0 || !#include('../computer_production').offline(e.game) || d.turn != e.game.get_turn()) { return 'City edit requires the current single-player turn'; }
	let city = null; for (base of e.game.bm.get_bases()) { if (base.id == d.base_id) { city = base; } }
	if (city == null || city.get_tile().is_locked() || city.get_size() != d.size || city.get_production() != d.production) { return 'City selection changed'; }
	if (d.kind == 'minerals') { if (#typeof(d.value) != 'Int' || d.value < 0 || d.value > 32767) { return 'Invalid mineral stock'; } }
	else { if (d.kind != 'increase' && (d.kind != 'decrease' || d.size <= 1)) { return 'Invalid population change'; } }
};
return {
	validate:validate,
	apply:(e) => {
		const reason = validate(e); if (#is_defined(reason)) { throw Error(reason); }
		const d = e.data;
		let city = null; for (base of e.game.bm.get_bases()) { if (base.id == d.base_id) { city = base; } }
		const r = {}; r.city = city;
		if (d.kind == 'minerals') {
			const next = #clone(d.production); next.minerals = d.value; city.restore_production(next,''); r.next = next;
		} else {
			const event = {caller:0,data:{}}; event.game = e.game; event.data.base = city;
			let handler = null;
			if (d.kind == 'increase') { event.data.automatic_growth = true; handler = #include('add_base_pop'); }
			else { const pops = city.get_pops(); event.data.pop = pops[#sizeof(pops)-1]; handler = #include('remove_base_pop'); }
			event.applied = handler.apply(event); r.event = event;
		}
		return r;
	},
	rollback:(e) => {
		const d = e.data; const r = e.applied;
		let live = false; for (base of e.game.bm.get_bases()) { if (base == r.city) { live = true; } }
		if (!live || d.turn != e.game.get_turn()) { throw Error('City edit expired'); }
		if (d.kind == 'minerals') {
			if (r.city.get_production() != r.next) { throw Error('Mineral stock has changed'); }
			r.city.restore_production(d.production,'');
		} else {
			if (r.city.get_size() != d.size + (d.kind == 'increase' ? 1 : (0-1))) { throw Error('Population has changed'); }
			if (d.kind == 'increase') { #include('add_base_pop').rollback(r.event); } else { #include('remove_base_pop').rollback(r.event); }
		}
	},
};
