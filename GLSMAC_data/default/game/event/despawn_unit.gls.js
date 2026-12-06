const losses = #include('../military_losses');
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
		// In the Conquer tutorial a city which has just lost its garrison
		// switches from Formers to a Scout before the separate capture move.
		if (#is_defined(e.game.victory) && u.health <= 0.0 && e.game.victory.view().enemy == u.owner) {
			const tile = u.get_tile(); const city = tile.get_base();
			if (city != null && #sizeof(tile.get_units()) == 1 && city.get_owner().id == u.owner &&
				city.get_production().choice_id == 'FORMERS') {
				saved.city = city; saved.previous = city.get_production();
				const next = #clone(saved.previous); next.choice_id = 'SCOUT_PATROL'; next.minerals = 0;
				city.restore_production(next,'');
			}
		}
		try { e.game.um.despawn_unit(u); }
		catch { : (err) => { if (#is_defined(saved.city)) { saved.city.restore_production(saved.previous,''); } throw err; } }
		if (saved.health <= 0.0 && saved.owner != null && #typeof(e.game.set) == 'Callable') {
			saved.loss_key = losses.remember(e.game,saved.owner.id,saved.def,saved.id);
		}
		return saved;
	},

	rollback: (e) => {
		const u = e.applied;
		if (#typeof(u.restore) == 'Callable') { u.restore(); }
		else {
			const restored = e.game.um.spawn_unit({id:u.id,def:u.def,owner:u.owner,tile:u.tile,morale:u.morale,health:u.health});
			restored.movement = u.movement; restored.moved_this_turn = u.moved;
			if (u.order == 'HOLD' || u.order == 'SENTRY') { restored.set_order(u.order); }
		}
		if (#is_defined(u.loss_key)) { losses.forget(e.game,u.loss_key,u.id); }
		if (#is_defined(u.city)) { u.city.restore_production(u.previous,''); }
	},

};
