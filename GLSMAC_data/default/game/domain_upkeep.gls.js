const work = #include('./terraforming');
const colony = #include('./colony');
const offline = #include('./computer_production').offline;
const sea_order = (game, unit) => {
	const current = unit.get_tile();
	if (current.is_land || unit.health <= 0.0 || current.is_locked()) { return; }
	if (unit.get_def().weapon == 17 && !#is_defined(game.validate_found_base(unit.id,unit.owner))) {
		game.event('computer_sea_founding',{unit_id:unit.id + 0,owner:unit.owner + 0,turn:game.get_turn()});
		return;
	}
	if (unit.get_def().can_terraform && current.get_base() == null && unit.get_order() == 'NO_ORDERS' && unit.movement > 0.0) {
		const flags = game.get_tm().get_terraforming(current.x,current.y);
		const action = flags.farm ? 'solar' : 'farm';
		const error = work.eligible(game,unit,action);
		if (!#is_defined(error) && !work.needs_confirmation(game,unit,action)) { work.start(game,unit,action); }
	}
};
return {
	configure:(game) => {
		game.get_um().on('computer_sea_order',(e) => { sea_order(game,e.unit); });
	},
	validate_founding:(e) => {
		const d = e.data;
		if (e.caller != 0 || !offline(e.game) || d.turn != e.game.get_turn() || !e.game.um.has_unit(d.unit_id)) { return 'Sea founding order expired'; }
		const pod = e.game.um.get_unit(d.unit_id);
		if (!pod.is_water || pod.owner != d.owner || e.game.get_player(d.owner).type != 'computer') { return 'Sea founding requires computer ownership'; }
		return colony.validate(e.game,d.unit_id,d.owner);
	},
};
