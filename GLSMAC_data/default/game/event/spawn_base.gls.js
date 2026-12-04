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
				let project = e.data.production_choice + ''; let opening = false;
				const owner = e.data.owner;
				if (e.data.opening_garrison == true && owner.type == 'computer' && e.game.get_turn() <= 1 && base.has_facility('HEADQUARTERS')) {
					const garrison = #include('../opening_garrison')(owner);
					if (garrison != null) { project = garrison.id; opening = true; }
				}
				base.select_production(project);
				if (opening) {
					const state = base.get_production(); state.minerals = owner.get_mineral_row_cost() / 2;
					base.restore_production(state,'');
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
