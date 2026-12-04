// Initial actor coordinates, owners, home cities and production stores from
// the clean Conquer launch observation. Faction slots are resolved at launch.
const explore_capital = #include('explore_capital');
const conquer_cities = [
	['Sparta Command','SPARTANS',22,26,2,'',22],
	['Gaia\'s High Garden','GAIANS',28,12,2,'FORMERS',0],
	['Ironholm','SPARTANS',23,21,1,'SCOUT_PATROL',6],
	['Bunker 118','SPARTANS',30,20,1,'SCOUT_PATROL',0],
	['Virgin Soil','GAIANS',23,13,1,'SCOUT_PATROL',0],
	['U.N. Health Authority','PEACEKEEPERS',5,19,1,'SCOUT_PATROL',0],
];
const conquer_units = [
	['ScoutPatrol',0,22,26],['ScoutPatrol',2,25,23],['UnityRover',3,30,22],
	['ScoutPatrol',4,23,13],['ScoutPatrol',1,28,12],['UnityRover',4,26,14],
	['UnityRover',2,26,20],['UnityRover',2,23,21],['Formers',0,24,24],
];
const prepare = (game,id) => {
	if (id == 'dogpile') { #include('dogpile').prepare(game); }
	else {
		// The stock Explore grid has three nine-cell rows for a Spartan Colony Pod.
		if (id == 'explore') { game.get_settings().global.map.preset_level = 0; }
		game.set('scenario_year_offset',id == 'conquer' ? 68 : 11);
	}
	// Compact rules can omit prototype 11. Both Classic multiplayer Dogpile
	// and Conquer observations identify it as the two-move Unity Rover.
	const rover = id == 'conquer' || id == 'dogpile';
	if (!rover || !game.um.has_unit_definition('UnityRover')) {
		game.event('define_unit',{id:rover ? 'UnityRover' : 'ScenarioDesign320',data:{name:rover ? 'Unity Rover' : '',morale:'STANDARD',type:'static',
			movement_type:'land',movement_per_turn:2,combat:{kind:'conventional',offense:1,defense:1,reactor:1},
			render:#include('../../units/render')({id:'UnityRover'})}});
	}
	for (player of game.get_players()) {
		for (entry of game.get('starting_unit_rules')) {
			game.event('add_production_choice',{player:player,id:entry.choice,data:{type:'unit',id:entry.id,cost:entry.rows * 10,cost_rows:entry.rows,population_cost:entry.population}});
		}
	}
};
const start = (game,id) => {
	if (#sizeof(game.bm.get_bases()) > 0) { return; }
	if (id == 'dogpile') { #include('dogpile').start(game); return; }
	const conquer = id == 'conquer'; const owners = {};
	const terrain = [];
	if (conquer) {
		terrain :+ {x:24,y:12,canonical:{elevation:416,is_water:false}};
		if (game.tm.get_tile(24,14).is_land) { terrain :+ {x:24,y:14,canonical:{elevation:(0-100),is_water:true}}; }
	} else {
		for (point of [[22,26],[28,12],[24,24],[29,21],[24,18]]) {
			if (!game.tm.get_tile(point[0],point[1]).is_land) {
				terrain :+ {x:point[0],y:point[1],canonical:{elevation:100,is_water:false}};
			}
		}
	}
	if (#sizeof(terrain) > 0) { game.tm.apply_terrain(terrain,[]); }
	if (!conquer) { explore_capital.prepare(game); }
	for (actor of game.get_players()) { const faction = actor.get_faction().id; owners[faction] = actor; }
	const sparta = owners.SPARTANS; const gaia = owners.GAIANS;
	const cities = []; const rows = conquer ? conquer_cities : [['Sparta Command','SPARTANS',22,26,2,'COLONY_POD',22],['Gaia\'s High Garden','GAIANS',28,12,1,'FORMERS',0]];
	for (row of rows) {
		const tile = game.tm.get_tile(row[2],row[3]);
		const facilities = []; if (#sizeof(cities) == 0) { facilities :+ 'HEADQUARTERS'; }
		const faction = row[1]; const city = game.bm.spawn_base(owners[faction],tile,{name:row[0],facilities:facilities});
		if (!conquer && #sizeof(cities) == 0) { explore_capital.populate(game,city); }
		else { for (let i = 0; i < row[4]; i++) { city.create_pop({type:'DOCTOR'}); } }
		city.restore_production({choice_id:row[5],minerals:row[6],last_processed_turn:game.get_turn()},'');
		// The stock project identifier is visible even though its name and recipe are unknown.
		if (conquer && #sizeof(cities) == 0) { city.set('scenario_starting_design',321); }
		cities :+ city;
	}
	const units = conquer ? conquer_units : [['ScoutPatrol',0,22,26],['ScenarioDesign320',0,24,24]];
	let index = 0;
	for (row of units) {
		const home = row[1]; const city = cities[home];
		const data = {def:row[0],health:1.0,morale:1}; data.owner = city.get_owner(); data.tile = game.tm.get_tile(row[2],row[3]);
		const unit = game.um.spawn_unit(data); unit.set_terraform_home(city.id);
		if (index == 0) { unit.set_order('HOLD'); }
		if (index == (conquer ? 2 : 1)) { game.select_unit(unit); }
		index++;
	}
	if (!conquer) {
		for (point of [[29,21],[24,18]]) {
			game.um.spawn_unit({def:'MindWorms',owner:null,tile:game.tm.get_tile(point[0],point[1]),morale:1,health:1.0});
		}
	}
	const balance = sparta.get_energy_state().credits;
	sparta.change_energy((conquer ? 91 : 120) - balance,balance,game.get_turn());
	const required = conquer ? 3 : 4;
	game.set('scenario_settings',{stock:id,rules:0,victory:conquer ? 0 : 16,parameters:[required,required,100,100,2100,2500,(0-1)]});
	game.victory.configure(sparta.id,conquer ? gaia.id : (0-1),2500,required,100,100,conquer ? 1 : 0,false,false);
	if (conquer) {
		// Capturing High Garden diverts 87 credits. Virgin Soil awards zero.
		game.victory.set_capture_award(cities[1].id,87);
		game.diplomacy.engage(sparta.id,gaia.id);
	}
};
// The Conquer governor changes these two orders at distinct observed boundaries.
const retool = (city,choice) => {
	const before = city.get_production(); const after = #clone(before);
	after.choice_id = choice; city.restore_production(after,''); return before;
};
const capture_review_city = (game,caller) => {
	const settings = game.get('scenario_settings');
	if (#typeof(settings) != 'Object' || settings.stock != 'conquer') { return null; }
	const state = game.victory.view();
	if (caller != state.owner) { return null; }
	const captured = game.tm.get_tile(28,12).get_base(); const remaining = game.tm.get_tile(23,13).get_base();
	if (captured == null || captured.get_owner().id != caller || remaining == null || remaining.get_owner().id != state.enemy ||
		remaining.get_production().choice_id != 'SCOUT_PATROL') { return null; }
	return remaining;
};
const upkeep = (game) => {
	const settings = game.get('scenario_settings');
	if (#typeof(settings) != 'Object' || settings.stock != 'conquer' || game.get_year() != 2170) { return; }
	const city = game.tm.get_tile(5,19).get_base();
	if (city != null && city.get_owner().get_faction().id == 'PEACEKEEPERS' && city.get_production().choice_id == 'SCOUT_PATROL') {
		retool(city,'COLONY_POD');
	}
};
return {prepare:prepare,start:start,capture_review_city:capture_review_city,retool:retool,upkeep:upkeep};
