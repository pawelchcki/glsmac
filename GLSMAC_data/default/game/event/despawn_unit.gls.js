return {

	validate: (e) => {
		if (e.caller != 0) {
			return 'Only master is allowed to despawn units';
		}
	},

	apply: (e) => {
		const u = e.data.unit;
		const saved = {id:u.id,def:u.get_def().id,tile:u.get_tile(),owner:u.get_owner(),
			morale:u.morale + 0,health:u.health + 0.0,movement:u.movement + 0.0,moved:u.moved_this_turn == true,order:u.get_order()};
		if (#typeof(u.casualty_restorer) == 'Callable') { saved.restore = u.casualty_restorer(true); }
		e.game.um.despawn_unit(u);
		return saved;
	},

	rollback: (e) => {
		const u = e.applied;
		if (#typeof(u.restore) == 'Callable') { u.restore(); return; }
		const restored = e.game.um.spawn_unit({id:u.id,def:u.def,owner:u.owner,tile:u.tile,morale:u.morale,health:u.health});
		restored.movement = u.movement; restored.moved_this_turn = u.moved;
		if (u.order == 'HOLD' || u.order == 'SENTRY') { restored.set_order(u.order); }
	},

};
