const validate = (e) => {
	const d = e.data;
	if (d.turn != e.game.get_turn() || e.game.is_turn_complete(e.caller) || !e.game.um.has_unit(d.unit_id)) { return 'Order expired'; }
	const unit = e.game.um.get_unit(d.unit_id); const tile = unit.get_tile();
	if (unit.owner != e.caller || !unit.needs_orders() || tile.is_locked() || tile.x != d.x || tile.y != d.y ||
		#typeof(d.improvement) != 'String' || tile.terraforming[d.improvement] != true) { return 'Select an improvement at the active unit'; }
};
return {
	validate:validate,
	apply:(e) => { const reason = validate(e); if (#is_defined(reason)) { throw Error(reason); }
		const unit = e.game.um.get_unit(e.data.unit_id); const tile = unit.get_tile(); const items = #clone(tile.terraforming);
		items[e.data.improvement] = false;
		if (e.data.improvement == 'road') { items.mag_tube = false; }
		if (e.data.improvement == 'farm') { items.soil_enricher = false; }
		const r = {movement:unit.movement + 0.0,moved:unit.moved_this_turn == true};
		r.patch = e.game.tm.apply_terrain([{x:tile.x,y:tile.y,terraforming:items}],[]);
		unit.movement = 0.0; unit.moved_this_turn = true; return r;
	},
	rollback:(e) => {
		const unit = e.game.um.get_unit(e.data.unit_id);
		if (unit.owner != e.caller || unit.get_tile().x != e.data.x || unit.get_tile().y != e.data.y ||
			e.game.get_turn() != e.data.turn || unit.movement != 0.0 || !unit.moved_this_turn) { throw Error('Enhancement order is stale'); }
		e.game.tm.rollback_terrain(e.applied.patch); unit.movement = e.applied.movement; unit.moved_this_turn = e.applied.moved;
	},
};
