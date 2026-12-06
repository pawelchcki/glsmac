return (object) => {
	switch (#classof(object)) {
		case 'Unit': {
			let stats_str = '';
			// tmp
			const def = object.get_def();
			if (#is_defined(def.combat) && def.combat.kind != 'psi') {
				const stats = #to_string(def.combat.offense) + '-' + #to_string(def.combat.defense) + '-' + #to_string(#round(def.movement_per_turn));
				return '(' + stats + (def.combat.reactor > 1 ? '*' + #to_string(def.combat.reactor) : '') + ')';
			}
			if (def.id == 'SporeLauncher') {
				stats_str += '(?)';
			} else {
				stats_str += '?';
			}
			stats_str += ' - ? - ' + #to_string(#round(def.movement_per_turn));
			return stats_str;
		}
	}
	return '';
};
