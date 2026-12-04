const moralesets = [
	{
		id: 'NATIVE',
		data: [
			{name: 'Hatchling'},
			{name: 'Larval Mass'},
			{name: 'Pre-Boil'},
			{name: 'Boil'},
			{name: 'Mature Boil'},
			{name: 'Great Boil'},
			{name: 'Demon Boil'},
		]
	},
];
const unit_render = #include('./render');

const native_lifeform = (id, name, movement_type, movement_per_turn, base_y) => {
	return {
		id: id,
		data: {
			name: name,
			morale: 'NATIVE',
			type: 'static',
			movement_type: movement_type,
			movement_per_turn: movement_per_turn,
			render: {
				type: 'sprite',
				file: 'units.pcx',
				x: 2, y: base_y,
				w: 100, h: 75,
				cx: 53, cy: base_y + 51,
				morale_based_xshift: 102
			},
		},
	};
};

const units = [
	native_lifeform('FungalTower', 'Fungal Tower', 'immovable', 0, 79),
	native_lifeform('MindWorms', 'Mind Worms', 'land', 1, 233),
	native_lifeform('SeaLurk', 'Sea Lurk', 'water', 4, 310),
	native_lifeform('SporeLauncher', 'Spore Launcher', 'land', 1, 387),
	// Functional civilian prototype using the existing citizen portrait. This
	// static sprite does not reproduce the original human vehicle model.
	{
		id: 'ColonyPod',
		data: {
			name: 'Colony Pod', morale: 'NATIVE', type: 'static',
			movement_type: 'land', movement_per_turn: 1,
			render: {
				type: 'sprite', file: 'newicons.pcx',
				x: 79, y: 501, w: 38, h: 48, cx: 98, cy: 549,
			},
		},
	},
];

const result = {
	define: (game, rules) => {
		if (#is_defined(rules)) {
			game.event('define_moraleset', {id: 'NATIVE', data: rules.native_morale});
			game.event('define_moraleset', {id: 'STANDARD', data: rules.standard_morale});
		} else {

		for (moraleset of moralesets) {
			game.event('define_moraleset', moraleset);
		}
		}

		for (unit of units) {
			if (!#is_defined(rules) || unit.id != 'ColonyPod') { game.event('define_unit', unit); }
		}
		if (#is_defined(rules)) {
			const declared = #clone(rules.definitions);
			if (#is_defined(rules.opening_rover) && rules.opening_rover != null) {
				declared :+ #clone(rules.opening_rover);
				game.set('opening_rover_tech',rules.opening_rover.prerequisite);
			}
			if (#is_defined(rules.crawler) && rules.crawler != null) { declared :+ #clone(rules.crawler); }
			if (#is_defined(rules.domain_units)) { for (entry of rules.domain_units) { declared :+ #clone(entry); } }
			if (#is_defined(rules.artillery)) { for (gun of rules.artillery) { declared :+ #clone(gun); } }
			if (#is_defined(rules.probe_team) && rules.probe_team != null) { declared :+ #clone(rules.probe_team); }
			if (#is_defined(rules.sea_former) && rules.sea_former != null) { declared :+ #clone(rules.sea_former); }
			for (entry of declared) {
				// Static portrait until the game's conventional vehicle renderer
				// supports installed CVR models. Combat/morale remain real data.
				const data = {name: entry.name, morale: 'STANDARD', type: 'static',
					movement_type: #is_defined(entry.movement_type) ? entry.movement_type : 'land', movement_per_turn: entry.movement,
					render: unit_render(entry)};
				data.combat = entry.combat;
				if (#is_defined(entry.ability_flags)) { data.ability_flags = entry.ability_flags + 0; }
				// The installed Terraforming weapon role, not a translated name or
				// the broad civilian combat category, grants worker capability.
				data.can_terraform = entry.weapon_mode == 9;
				game.event('define_unit', {id: entry.id, data: data});
			}
		}

	},
};

return result;
