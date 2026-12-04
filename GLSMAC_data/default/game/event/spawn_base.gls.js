return {

	validate: (e) => {
		if (e.caller != 0) {
			return 'Only master is allowed to spawn bases';
		}
		if (#is_defined(e.data.initial_production) && #is_defined(e.data.production_choice)) { return 'Initial and active production choices cannot be combined'; }
	},

	apply: (e) => {
		const info = {
			facilities: e.data.facilities,
		};
		if (#is_defined(e.data.name)) { info.name = e.data.name; }
		if (#is_defined(e.data.initial_production)) { info.initial_production = e.data.initial_production; }
		const base = e.game.bm.spawn_base(e.data.owner, e.data.tile, info);
		if (#is_defined(e.data.production_choice)) {
			try {
				base.select_production(e.data.production_choice);
				if (e.data.opening_scout == true && e.data.owner.type == 'computer' && base.has_facility('HEADQUARTERS') && e.game.get_turn() <= 1) {
					const stock = base.get_production();
					stock.minerals = e.game.get_opening_scout_minerals();
					base.restore_production(stock,'');
					base.set('opening_scout',true);
				}
			}
			catch { : (error) => { e.game.bm.despawn_base(base); throw error; } }
		}

		return {
			base: base,
		};
	},

	rollback: (e) => {
		e.game.bm.despawn_base(e.applied.base);
	},

};
