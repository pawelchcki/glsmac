// A recycled or boarded unit is not a military loss. Count only destroyed
// faction units. Retain the identity so replaying a casualty cannot add it twice.
const key = (owner,definition) => { return 'military_losses_' + #to_string(owner) + '_' + definition; };
return {
	remember: (game,owner,definition,unit) => {
		const name = key(owner,definition); const previous = game.get(name);
		const ids = #is_defined(previous) ? #clone(previous) : [];
		for (id of ids) { if (id == unit) { return name; } }
		ids :+ (unit + 0); game.set(name,ids); return name;
	},
	forget: (game,name,unit) => {
		const ids = game.get(name); if (!#is_defined(ids)) { return; }
		const remaining = []; for (id of ids) { if (id != unit) { remaining :+ (id + 0); } }
		if (#sizeof(remaining) > 0) { game.set(name,remaining); } else { game.unset(name); }
	},
	count: (game,owner,definition) => {
		const ids = game.get(key(owner,definition)); let count = 0;
		if (#is_defined(ids)) {
			// Combat rollback can also restore a casualty directly from its native
			// receipt, before a presentation listener receives the nested undo.
			for (id of ids) { if (!game.get_um().has_unit(id)) { count++; } }
		}
		return count;
	},
};
