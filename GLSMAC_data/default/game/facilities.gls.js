const def = (game, id, name, description, hint, cost, cost_rows, pcx) => {
	game.event('define_base_facility', {
		id: id,
		def: {
			name: name,
			description: description,
			hint: hint,
			cost: cost,
			cost_rows: cost_rows,
			render: {
				type: 'sprite',
				file: 'facs/' + pcx,
				x: 0,
				y: 0,
				w: 215,
				h: 215,
			},
		},
	});
};

const result = {
	workshop: (game, document) => {
		const rows = [];
		for (section of document.ids()) {
			if (section == 'FACILITIES') {
				let index = 0;
				for (source of document.rows(section)) {
					index++;
					const label = #trim(source[0]);
					if (label == 'Perimeter Defense' || label == 'The Hunter-Seeker Algorithm' || label == 'Hunter-Seeker Algorithm') {
						const perimeter = label == 'Perimeter Defense';
						const id = perimeter ? 'PERIMETER_DEFENSE' : 'HUNTER_SEEKER'; const cost = #to_int(#trim(source[1]));
						const file = (index < 10 ? 'fac00' : (index < 100 ? 'fac0' : 'fac')) + #to_string(index) + '.pcx';
						def(game,id,label,perimeter ? 'Doubles defense against ground attacks' : 'Protects from probe teams',label,cost*10,cost,file);
						if (perimeter) { game.set('perimeter_available',true); }
						rows :+ {id:id,prerequisite:#trim(source[3])};
					}
					if (label == 'Command Center' || label == 'Skunkworks') {
						const id = label == 'Command Center' ? 'COMMAND_CENTER' : 'SKUNKWORKS';
						const cost = #to_int(#trim(source[1]));
						const digits = #to_string(index);
						const file = (index < 10 ? 'fac00' : (index < 100 ? 'fac0' : 'fac')) + digits + '.pcx';
						const effect = label == 'Command Center' ? '+2 Morale: Land' : 'Prototypes at normal mineral cost';
						def(game, id, label, effect, effect, cost * 10, cost, file);
						rows :+ {id: id, prerequisite: #trim(source[3])};
					}
				}
			}
		}
		game.set('workshop_facilities', rows);
	},
	// Ecology facilities are priced and unlocked by the installed rules table.
	configure_ecology: (game, document) => {
		const names = {};
		names['GENEJACK FACTORY'] = 'GENEJACK_FACTORY'; names['TREE FARM'] = 'TREE_FARM';
		names['HYBRID FOREST'] = 'HYBRID_FOREST'; names['CENTAURI PRESERVE'] = 'CENTAURI_PRESERVE'; names['PRESSURE DOME'] = 'PRESSURE_DOME';
		let available = false;
		if (#is_defined(document.ids)) { for (block of document.ids()) { if (block == 'FACILITIES') { available = true; } } }
		if (!available) { return; }
		const definitions = []; let number = 1;
		for (row of document.rows('FACILITIES')) {
			const name = #trim(row[0]); const key = #uppercase(name); const id = names[key];
			if (#is_defined(id) && #sizeof(row) >= 4) {
				const cost = #to_int(#trim(row[1]));
				if (id != 'PRESSURE_DOME') {
					const file = 'fac' + (number < 10 ? '00' : '0') + #to_string(number) + '.pcx';
					def(game,id,name,name,'Ecology',cost * 10,cost,file);
				}
				const token = #trim(row[3]);
				for (tech of game.get('technology_rules')) {
					if (tech.token == token) { definitions :+ {id:id + '',technology:tech.id + 0}; }
				}
			}
			number++;
		}
		game.on('turn',(e) => {
			if (!game.is_master() || game.get('technologies_initialized') != true) { return; }
			for (player of game.get_players()) {
				for (facility of definitions) {
					if (game.technologies.has_tech(facility.technology,player.id + 1)) {
						let owned = false;
						for (choice of player.get_production_choices()) { if (choice.id == facility.id) { owned = true; } }
						if (!owned) { game.event('add_production_choice',{player:player,id:facility.id,data:{type:'facility',id:facility.id}}); }
					}
				}
			}
		});
	},

	define: (game) => {

		def(game, 'HEADQUARTERS',
			'Headquarters',
			'Administrative center of your colony. +1 ENERGY. No inefficiency. Enemy probe teams may not attempt mind control here.',
			'Efficiency',
			40, 0,
			'fac001.pcx'
		);

		def(game, 'PRESSURE_DOME',
			'Pressure Dome', 'Protects a base from rising seas.', 'Flood protection',
			80, 8, 'fac026.pcx'
		);

		// Four declared rows use the bounded human preset factor when known.
		// The explicit32-mineral fallback covers unmodeled settings.
		def(game, 'RECYCLING_TANKS',
			'Recycling Tanks',
			'Increases NUTRIENT, MINERALS and ENERGY output of base square.',
			'Bonus Resources',
			32, 4,
			'fac003.pcx'
		);

	},
};

return result;
