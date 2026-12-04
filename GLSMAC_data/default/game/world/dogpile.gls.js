const roster = #include('dogpile_roster');
const prepare = (game) => {
	game.set('scenario_year_offset',150);
	for (row of roster.designs) {
		// Prefer the installed Probe Team's components and mission capability.
		if (row[0] != 'ProbeTeam' || game.get('probe_enabled') != true) {
			const data = {name:row[1],type:'static',morale:'STANDARD',movement_type:row[2],
				movement_per_turn:row[3],render:#include('../../units/render')({id:row[0]})};
			data.can_terraform = row[1] == 'Fungicidal Formers';
			const civilian = data.can_terraform || row[0] == 'ProbeTeam';
			let attack = 1; let defense = 1;
			for (word of #split(row[1],' ')) {
				if (word == 'Chaos') { attack = 8; }
				if (word == 'Missile') { attack = 6; }
				if (word == 'Plasma') { defense = 3; }
			}
			data.combat = {kind:civilian ? 'civilian' : 'conventional',offense:civilian ? 0 : attack,defense:defense,reactor:1};
			game.event('define_unit',{id:row[0],data:data});
		}
	}
};
const start = (game) => {
	const owners = {};
	for (player of game.get_players()) { owners[player.get_faction().id] = player; }
	const cities = [];
	const objectives = [];
	const terrain = [];
	const classes = {};
	const set_ground = (x,y,water) => {
		const key = #to_string(x) + ',' + #to_string(y);
		if (#is_defined(classes[key])) { return; }
		classes[key] = water;
		if (game.tm.get_tile(x,y).is_water != water) {
			terrain :+ {x:x + 0,y:y + 0,canonical:{elevation:water ? (0-100) : 100,is_water:water}};
		}
	};
	for (row of roster.cities) { set_ground(row[2],row[3],false); }
	for (row of roster.units) {
		let domain = 'land';
		for (entry of roster.designs) { if (entry[0] == row[0]) { domain = entry[2] + ''; } }
		if (domain != 'air') { set_ground(row[2],row[3],domain == 'water'); }
	}
	if (#sizeof(terrain) > 0) { game.tm.apply_terrain(terrain,[]); }
	for (row of roster.cities) {
		const faction = row[1]; const tile = game.tm.get_tile(row[2],row[3]);
		const facilities = [];
		if (row[0] == 'The Hive' || row[0] == 'Sparta Command' || row[0] == 'New Jerusalem') { facilities :+ 'HEADQUARTERS'; }
		const city = game.bm.spawn_base(owners[faction],tile,{name:row[0],facilities:facilities});
		// The capture identifies city sizes but not worked plots. Occupy
		// available plots once; each tile can support a single worker.
		let assigned = 0;
		for (tile of city.get_unworked_tiles()) {
			if (assigned < row[4] && tile.get_base() == null && !tile.has('working_pop') &&
				#include('../base_work').workable_tile(game,city,tile)) {
				const pop = city.create_pop({type:'WORKER'});
				game.get('f_base_pop_work_tile')(city,pop,tile); assigned++;
			}
		}
		while (assigned < row[4]) { city.create_pop({type:'DOCTOR'}); assigned++; }
		city.set('accumulated_nutrients',#max(0,0 - game.get('f_base_get_pending_growth')(city)));
		if (faction == 'HIVE') { objectives :+ city.id; }
		cities :+ city;
	}
	let spartan_focus = 0; let hive_focus = 0; let hive_capital = 0;
	for (pair of [[owners.HIVE.id,owners.SPARTANS.id,24],[owners.HIVE.id,owners.BELIEVERS.id,24],[owners.SPARTANS.id,owners.BELIEVERS.id,12]]) {
		for (dir of [[pair[0],pair[1]],[pair[1],pair[0]]]) {
			game.set_relationship(dir[0],dir[1],game.get_relationship(dir[0],dir[1]),pair[2]);
		}
	}
	for (row of roster.units) {
		const faction = row[1]; const data = {def:row[0],morale:1,health:1.0};
		data.owner = owners[faction]; data.tile = game.tm.get_tile(row[2],row[3]);
		const unit = game.um.spawn_unit(data);
		if (row[0] == 'Dogpile344' && row[2] == 8 && row[3] == 48) { spartan_focus = unit.id; }
		if (row[0] == 'ProbeTeam' && row[2] == 20 && row[3] == 42) { hive_focus = unit.id; }
		if (row[0] == 'Dogpile128' && row[2] == 3 && row[3] == 39) { hive_capital = unit.id; }
		const home = row[4];
		if (home >= 0) { unit.set_terraform_home(cities[home].id); }
		if (row[5] == 'farm' || row[5] == 'road') {
			const action = row[5];
			const rule = #include('../terraforming').describe(game,unit,action);
			unit.set_terraforming({action:action,work_units:0,required_work:rule.turns * 2,last_turn:game.get_turn(),
				previous_work_units:0,previous_movement:1.0,previous_moved:false,tile_x:row[2],tile_y:row[3],active:true});
		} else { unit.set_order(row[5]); }
		unit.movement = unit.get_def().movement_per_turn - #to_float(row[6]) / 3.0;
	}
	for (entry of [['HIVE',449],['SPARTANS',486],['BELIEVERS',300]]) {
		const faction = entry[0]; const owner = owners[faction]; const balance = owner.get_energy_state().credits;
		owner.credit_energy_income(entry[1] - balance,game.get_turn());
	}
	// The dossier marks discoveries the Hive lacks with an asterisk.
	const shared = [
		'BIOGENETICS','INDUSTRIAL BASE','INFORMATION NETWORKS','APPLIED PHYSICS',
		'SOCIAL PSYCH','DOCTRINE: MOBILITY','CENTAURI ECOLOGY','NONLINEAR MATHEMATICS',
		'ADVANCED SUBATOMIC THEORY','HIGH ENERGY CHEMISTRY','ADVANCED MILITARY ALGORITHMS','POLYMORPHIC SOFTWARE',
		'PLANETARY NETWORKS','DOCTRINE: INITIATIVE','DOCTRINE: FLEXIBILITY','INTELLECTUAL INTEGRITY',
		'SYNTHETIC FOSSIL FUELS','DOCTRINE: AIR POWER','DOCTRINE: LOYALTY','ETHICAL CALCULUS',
		'INDUSTRIAL ECONOMICS','INDUSTRIAL AUTOMATION','CENTAURI MEDITATION','SECRETS OF THE HUMAN BRAIN',
		'GENE SPLICING','BIO-ENGINEERING','NEURAL GRAFTING','CENTAURI EMPATHY',
		'ECOLOGICAL ENGINEERING','OPTICAL COMPUTERS',
	];
	const exclusive = [
		'SUPERCONDUCTOR','FUSION POWER','SUPERSTRING THEORY','PRE-SENTIENT ALGORITHMS',
		'CYBERETHICS',
	];
	const tech_rules = game.get('technology_rules');
	if (#typeof(tech_rules) == 'Array') {
		for (entry of tech_rules) {
			const name = #uppercase(entry.name);
			let common = false; for (label of shared) { if (label == name) { common = true; } }
			let unique = false; for (label of exclusive) { if (label == name) { unique = true; } }
			if (common || unique) {
				const row = game.technologies.get(entry.id); let mask = row[1];
				for (slot of [owners.BELIEVERS.id,owners.HIVE.id]) {
					if ((common || slot == owners.BELIEVERS.id) && !game.technologies.has_tech(entry.id,slot + 1)) {
						let bit = 2; for (let b = 0; b < slot; b++) { bit *= 2; }
						mask += bit;
					}
				}
				game.technologies.set(entry.id,row[0],mask,row[2]);
			}
		}
	}
	const believer = owners.BELIEVERS;
	const policies = [3,2,1,0]; const allocation = believer.get_social_allocation();
	if (!#is_defined(believer.validate_social_policy(policies,allocation,game.get_turn()))) {
		believer.apply_social_policy(policies,allocation,game.get_turn());
		const balance = believer.get_energy_state().credits;
		believer.change_energy(300 - balance,balance,game.get_turn());
	}
	game.set('scenario_settings',{stock:'dogpile',rules:0,victory:0,objectives:objectives,
		hive_focus:hive_focus,spartan_focus:spartan_focus,hive_capital:hive_capital,parameters:[11,11,100,100,2100,2300,(0-1)]});
};
const controlled = (game,settings) => {
	let count = 0;
	for (city of game.bm.get_bases()) {
		if (city.get_owner().id == game.get_player().id) {
			for (id of settings.objectives) { if (city.id == id) { count++; } }
		}
	}
	return count;
};
return {prepare:prepare,start:start,controlled:controlled};
