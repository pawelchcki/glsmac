// Installed basic units plus an explicit application Sea Former composition.
// The latter does not enable the disabled predefined Sea Formers template.
const field = (row, index) => {
	if (index >= #sizeof(row)) { throw Error('Incomplete SMAC unit component row'); }
	return #trim(row[index] + '');
};
const integer = (row, index, low, high) => {
	const text = field(row, index); let value = 0;
	try { value = #to_int(text); } catch { : (e) => { throw Error('SMAC unit component must be an integer'); } }
	if (#to_string(value) != text || value < low || value > high) { throw Error('Unsupported SMAC unit component value'); }
	return value;
};
const find = (rows, column, name) => {
	let result = null; let index = 0;
	for (row of rows) {
		if (field(row, column) == name) {
			if (result != null) { throw Error('Ambiguous SMAC unit component: ' + name); }
			result = {index: index}; result.row = row;
		}
		index++;
	}
	if (result == null) { throw Error('Missing SMAC unit component: ' + name); }
	return result;
};

return {
	parse: (document) => {
		const rows = document.rows('UNITS');
		if (#sizeof(rows) < 4 || integer(rows[0], 0, 3, 128) != #sizeof(rows) - 1) { throw Error('Invalid SMAC predefined unit count'); }
		const chassis = document.rows('CHASSIS'); const weapons = document.rows('WEAPONS');
		const armors = document.rows('DEFENSES'); const reactors = document.rows('REACTORS');
		if (#sizeof(reactors) < 1) { throw Error('Missing SMAC fission reactor'); }
		integer(reactors[0], 2, 1, 1);
		const definitions = []; let ordinal = 1;
		for (entry of [{id: 'ColonyPod', choice: 'COLONY_POD', mode: 8, population: 1},
			{id: 'Formers', choice: 'FORMERS', mode: 9, population: 0},
			{id: 'ScoutPatrol', choice: 'SCOUT_PATROL', mode: 0, population: 0}]) {
			const row = rows[ordinal]; ordinal++;
			const component_c = find(chassis, 0, field(row, 1)); const component_w = find(weapons, 1, field(row, 2));
			const component_a = find(armors, 1, field(row, 3));
			const c = component_c.row; const w = component_w.row; const a = component_a.row;
			const name = field(row, 0); const prerequisite = field(row, 7);
			if (name == '' || prerequisite == '' || field(row, 9) != '00000000000000000000000000') { throw Error('Unsupported SMAC basic unit declaration'); }
			const declared_rows = integer(row, 5, 0, 100);
			integer(row, 6, 0, 0); integer(row, 8, (0 - 1), (0 - 1));
			integer(c, 9, 0, 0); // land triad
			const mode = integer(w, 3, 0, 14);
			if (mode != entry.mode) { throw Error('SMAC basic unit weapon role changed'); }
			const offense = integer(w, 2, 0, 99); const defense = integer(a, 2, 1, 99);
			if ((mode == 0 && offense == 0) || (mode != 0 && offense != 0)) { throw Error('Invalid SMAC basic unit offense'); }
			definitions :+ {
				id: entry.id, choice: entry.choice, name: name, prerequisite: prerequisite, population: entry.population,
				source_components: {prototype: ordinal - 2, chassis: component_c.index, weapon: component_w.index, armor: component_a.index, reactor: 0},
				declared_rows: declared_rows,
				movement: integer(c, 8, 1, 8), chassis_cost: integer(c, 12, 1, 32),
				weapon_mode: mode, weapon_cost: integer(w, 4, 1, 32), armor_cost: integer(a, 4, 1, 32),
				combat: {kind: mode == 0 ? 'conventional' : 'civilian', offense: offense, defense: defense, reactor: 1},
			};
		}
		let crawler = null;
		if (#sizeof(rows) > 6 && #sizeof(weapons) > 20 && field(rows[6], 2) == field(weapons[20], 1)) {
			const row = rows[6];
			const c = find(chassis, 0, field(row, 1)).row;
			const w = find(weapons, 1, field(row, 2)).row;
			const a = find(armors, 1, field(row, 3)).row;
			crawler = {id:'SupplyCrawler', name:field(row,0), prerequisite:field(row,7),
				movement:integer(c,8,1,8), weapon_mode:integer(w,3,0,14),
				declared_rows:integer(row,5,0,100), chassis_cost:integer(c,12,1,32), weapon_cost:integer(w,4,1,32), armor_cost:integer(a,4,1,32),
				combat:{kind:'civilian', offense:0, defense:integer(a,2,1,99), reactor:1}};
		}
		let sea_former = null;
		// Foil is the fourth installed chassis. Compact legacy source profiles may
		// omit naval components; they do not acquire an invented fallback hull.
		if (#sizeof(chassis) > 3) {
			const foil = chassis[3]; integer(foil, 9, 1, 1);
			const worker = definitions[1];
			sea_former = #clone(worker);
			sea_former.id = 'SeaFormers'; sea_former.choice = 'SEA_FORMERS';
			sea_former.name = field(foil, 0) + ' ' + worker.name;
			sea_former.prerequisite = 'None'; sea_former.declared_rows = 0;
			sea_former.movement = integer(foil, 8, 1, 8); sea_former.movement_type = 'water';
			sea_former.chassis_cost = integer(foil, 12, 1, 32);
			sea_former.source_components.prototype = null; sea_former.source_components.chassis = 3;
			sea_former.application_recipe = 'foil-terraform-module-v1';
		}
		// A mobile opening Scout uses the installed Speeder chassis with the
		// basic Patrol's weapon and armor. Compact rules may omit that chassis.
		let rover = null;
		if (#sizeof(chassis) > 1 && field(chassis[1],0) == 'Speeder') {
			rover = #clone(definitions[2]);
			rover.id = 'ScoutRover'; rover.name = 'Scout Rover';
			rover.prerequisite = field(chassis[1],14);
			rover.movement = integer(chassis[1],8,1,8);
			rover.source_components.prototype = null; rover.source_components.chassis = 1;
		}
		const guns = [];
		// Predefined design rows follow the count header. Only import the
		// observed combat module and its declared heavy artillery bit.
		for (let slot = 23; slot + 1 < #sizeof(rows); slot++) {
			const row = rows[slot + 1];
			if (#sizeof(row) >= 10 && field(row,9) == '00000000001000000000000000') {
				const c = find(chassis,0,field(row,1)).row; const w = find(weapons,1,field(row,2)).row;
				const a = find(armors,1,field(row,3)).row;
				if (integer(c,9,0,2) == 0 && integer(w,3,0,14) == 0) {
					guns :+ {id:'Artillery_' + #to_string(slot), slot:slot + 0, name:field(row,0), movement:integer(c,8,1,8),
						weapon_mode:0, ability_flags:32768, combat:{kind:'conventional',offense:integer(w,2,1,99),defense:integer(a,2,1,99),reactor:1}};
				}
			}
		}
		const morale = document.rows('MORALE');
		if (#sizeof(morale) != 7) { throw Error('SMAC morale table requires seven levels'); }
		const standard = []; const native = [];
		for (row of morale) {
			const normal_name = field(row, 0); const native_name = field(row, 1);
			if (normal_name == '' || native_name == '') { throw Error('Missing SMAC morale name'); }
			standard :+ {name: normal_name}; native :+ {name: native_name};
		}
		return {opening_rover:rover, artillery:guns, crawler: crawler, domain_units: #include('./domain_units').parse(document), definitions: definitions, probe_team: #include('./probe_rules').parse(document), sea_former: sea_former, standard_morale: standard, native_morale: native};
	},
	materialize_sea_former: (um, rules) => {
		if (!#is_defined(rules.sea_former) || rules.sea_former == null) { return null; }
		const row = #clone(rules.sea_former);
		row.rows = um.get_prototype_base_cost(row.chassis_cost, 0, false, row.combat.offense,
			row.weapon_mode, row.weapon_cost, row.armor_cost, row.combat.reactor);
		return row;
	},
	materialize: (um, rules) => {
		const result = [];
		for (entry of rules.definitions) {
			const row = #clone(entry);
			row.rows = entry.declared_rows > 0 ? entry.declared_rows : um.get_prototype_base_cost(entry.chassis_cost, 0, false, entry.combat.offense,
				entry.weapon_mode, entry.weapon_cost, entry.armor_cost, entry.combat.reactor);
			result :+ row;
		}
		return result;
	},
};
