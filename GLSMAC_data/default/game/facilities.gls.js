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
					if (label == 'The Hunter-Seeker Algorithm' || label == 'Hunter-Seeker Algorithm') {
						const id = 'HUNTER_SEEKER_ALGORITHM'; const cost = #to_int(#trim(source[1]));
						const file = (index < 10 ? 'fac00' : (index < 100 ? 'fac0' : 'fac')) + #to_string(index) + '.pcx';
						def(game,id,label,'Protects from probe teams',label,cost*10,cost,file);
						rows :+ {id:id,prerequisite:#trim(source[3])};
					}
					if (label == 'Command Center' || label == 'Skunkworks' || label == 'Perimeter Defense' || (label == 'The Neural Amplifier' || label == 'Neural Amplifier')) {
						const id = label == 'Command Center' ? 'COMMAND_CENTER' : (label == 'Skunkworks' ? 'SKUNKWORKS' : (label == 'Perimeter Defense' ? 'PERIMETER_DEFENSE' : 'NEURAL_AMPLIFIER'));
						if (id == 'PERIMETER_DEFENSE') { game.set('perimeter_available',true); }
						const cost = #to_int(#trim(source[1]));
						const digits = #to_string(index);
						const file = (index < 10 ? 'fac00' : (index < 100 ? 'fac0' : 'fac')) + digits + '.pcx';
						const effect = label == 'Command Center' ? '+2 Morale: Land' : (id == 'SKUNKWORKS' ? 'Prototypes at normal mineral cost' : (id == 'PERIMETER_DEFENSE' ? '+100% land defense' : '+50% psi defense'));
						def(game, id, label, effect, effect, cost * 10, cost, file);
						rows :+ {id: id, prerequisite: #trim(source[3])};
					}
				}
			}
		}
		game.set('workshop_facilities', rows);
	},
	// The installed table supplies the mineral rows, nominal upkeep and technology
	// prerequisite. Orbital launches and stockpiling have their own production types.
	configure_ecology: (game, document, faction_grants) => {
		let available = false;
		if (#is_defined(document.ids)) { for (block of document.ids()) { if (block == 'FACILITIES') { available = true; } } }
		if (!available) { return false; }
		const definitions = []; let number = 0;
		const excluded = ['STOCKPILE_ENERGY','SKY_HYDROPONICS_LAB','ORBITAL_POWER_TRANSMITTER',
			'NESSUS_MINING_STATION','ORBITAL_DEFENSE_POD'];
		for (row of document.rows('FACILITIES')) {
			number++;
			if (#sizeof(row) < 4) { continue; }
			const name = #trim(row[0]); const token = #trim(row[3]);
			let id = '';
			for (word of #split(#uppercase(name),' ')) {
				for (part of #split(word,'-')) {
					if (part != '' && (id != '' || part != 'THE')) { id = id + (id == '' ? '' : '_') + part; }
				}
			}
			if (id == 'CITIZENS\'_DEFENSE_FORCE') { id = 'CITIZENS_DEFENSE_FORCE'; }
			let skip = id == '' || token == 'Disable';
			for (special of excluded) { if (id == special) { skip = true; } }
			if (skip) { continue; }
			let prerequisite = token == 'None' ? (0 - 1) : (0 - 2);
			for (tech of game.get('technology_rules')) { if (token == tech.token) { prerequisite = tech.id + 0; } }
			const grants = [];
			if (#typeof(faction_grants) == 'Object') {
				for (faction in faction_grants) {
					for (index of faction_grants[faction]) { if (index == number) { grants :+ (faction + ''); } }
				}
			}
			const rows = #to_int(#trim(row[1])); const upkeep = #to_int(#trim(row[2]));
			const file = 'fac' + #pad(#to_string(number),'left',3,'0') + '.pcx';
			let description = name;
			if (id == 'HEADQUARTERS') { description = 'Efficiency'; }
			if (id == 'RECYCLING_TANKS') { description = 'Bonus Resources'; }
			const info = {name:name,description:description,hint:description,cost:rows * 10,cost_rows:rows,maintenance:upkeep,
				prerequisite:prerequisite,grants:grants,render:{type:'sprite',file:'facs/' + file,x:0,y:0,w:215,h:215}};
			game.event('define_base_facility',{id:id,def:info});
			definitions :+ {id:id + '',technology:prerequisite + 0,token:token + ''};
		}
		if (#typeof(game.set) == 'Callable') { game.set('facility_catalog', definitions); }
		game.on('turn',(e) => {
			if (!game.is_master() || game.get('technologies_initialized') != true) { return; }
			for (player of game.get_players()) {
				if (#typeof(player.is_alive) == 'Callable' && !player.is_alive()) { continue; }
				for (facility of definitions) {
					if (facility.technology == (0 - 1) || game.technologies.has_tech(facility.technology,player.id + 1)) {
						let owned = false;
						for (choice of player.get_production_choices()) { if (choice.id == facility.id) { owned = true; } }
						if (!owned) { game.event('add_production_choice',{player:player,id:facility.id,data:{type:'facility',id:facility.id}}); }
					}
				}
			}
		});
		return true;
	},

	define: (game, catalog) => {
		const loaded = {};
		const has_catalog = #typeof(catalog) == 'Array';
		if (has_catalog) { for (entry of catalog) { loaded[entry.id] = true; } }
		if (!#is_defined(loaded.HEADQUARTERS)) {
			def(game,'HEADQUARTERS','Headquarters','Administrative center. +1 ENERGY.','Efficiency',has_catalog ? 50 : 40,has_catalog ? 5 : 0,'fac001.pcx');
		}
		if (!#is_defined(loaded.PRESSURE_DOME)) {
			def(game,'PRESSURE_DOME','Pressure Dome','Protects a base from rising seas.','Flood protection',80,8,'fac026.pcx');
		}
		if (!#is_defined(loaded.RECYCLING_TANKS)) {
			def(game,'RECYCLING_TANKS','Recycling Tanks','Increases NUTRIENT, MINERALS and ENERGY output of base square.',
				'Bonus Resources',32,4,'fac003.pcx');
		}
	},
};

return result;
