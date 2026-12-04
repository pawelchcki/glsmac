const orders = #include('../unit_orders');
const validate = (e) => {
	const error = orders.validate(e,true); if (#is_defined(error)) { return error; }
	const unit = orders.resolve(e.game,e.data);
	if (!unit.is_land || !#include('../unit_abilities').has(unit,16)) { return 'Drop Pods required'; }
	const tile = unit.get_tile(); const tm = e.game.get_tm(); const d = e.data;
	if (d.turn != e.game.get_turn() || d.from_x != tile.x || d.from_y != tile.y) { return 'Airdrop order has expired'; }
	if (#typeof(d.x) != 'Int' || #typeof(d.y) != 'Int' || d.x < 0 || d.x >= tm.get_map_width() ||
		d.y < 0 || d.y >= tm.get_map_height() || d.x % 2 != d.y % 2) { return 'Invalid airdrop coordinates'; }
	const dx = #max(d.x - tile.x, tile.x - d.x); const dy = #max(d.y - tile.y,tile.y - d.y);
	if (#min(dx,tm.get_map_width() - dx) + dy > 16) { return 'Airdrops are limited to eight squares'; }
	const target = tm.get_tile(d.x,d.y);
	if (target == tile || target.is_locked() || target.is_water || unit.health <= 0.2) { return 'Airdrop cannot land here'; }
	const friendly = #include('../pact').friendly;
	const base = target.get_base();
	if (base != null && !friendly(e.game,unit.owner,base.get_owner().id)) { return 'Target base is occupied'; }
	for (peer of target.get_units()) { if (!friendly(e.game,unit.owner,peer.owner)) { return 'Target tile is occupied'; } }
};
return {
	validate:validate,
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const unit = orders.resolve(e.game,e.data); const hp = unit.health + 0.0;
		const receipt = {before:hp,completed:false}; receipt.unit = unit;
		unit.move_to_tile(e.game.get_tm().get_tile(e.data.x,e.data.y),() => {
			unit.health = hp - 0.2; receipt.after = unit.health + 0.0; receipt.completed = true;
		});
		return receipt;
	},
	rollback:(e) => {
		const unit = orders.resolve(e.game,e.data); const r = e.applied;
		if (unit == null || unit != r.unit || !r.completed || unit.health != r.after || unit.get_tile().x != e.data.x ||
			unit.get_tile().y != e.data.y || e.game.get_turn() != e.data.turn) { throw Error('Airdrop receipt is stale'); }
		unit.move_to_tile(e.game.get_tm().get_tile(e.data.from_x,e.data.from_y),() => { unit.health = r.before; });
	},
};
