// Inputs and expected observations come separately from planet_replay.py.
// Rendering, AI decisions and city resource processing are outside the projection.
const prepare = (row) => {
	const f = test.natural_startup_fixture(40,80,'flat-arid');
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'],'Citizen');
	f.configure_declared_world();
	const game = f.game; const tm = game.get_tm();
	const center = tm.get_tile(19,67);
	const player = game.get_player(0);
	f.with_write(() => {
		for (point of row.tiles) {
			const patch = {x:point[0],y:point[1],canonical:{elevation:point[2],is_water:point[2] < 0}};
			if (row.shore) {
				const items = tm.get_terrain_state(point[0],point[1]).terraforming;
				items.farm = true; items.road = true; patch.terraforming = items;
			}
			tm.apply_terrain([patch],[]);
		}
		const facilities = ['HEADQUARTERS']; if (row.dome) { facilities :+ 'PRESSURE_DOME'; }
		const base = game.bm.spawn_base(player,center,{facilities:facilities});
		if (#is_defined(row.nutrients)) { base.set('accumulated_nutrients',row.nutrients); }
		for (let i = 0; i < row.population; i++) { base.create_pop({type:'DOCTOR'}); }
		const tile = row.shore ? tm.get_tile(21,67) : center;
		game.um.spawn_unit({def:'ScoutPatrol',owner:player,tile:tile,morale:1,health:1.0});
	});
	return f;
};

const sea = (row) => {
	const f = prepare(row); const game = f.game; const tm = game.get_tm();
	const schedule = #include('../default/game/event/schedule_climate');
	const event = {caller:0,data:{pending:row.pending,progress:row.progress,increment:1,threshold:20,sunspots:0}};
	event.game = game;
	test.assert(!#is_defined(schedule.validate(event)));
	const notices = [];
	game.on('sea_level_changed',(e) => { notices :+ e.direction; });
	f.with_write(() => { schedule.apply(event); game.advance_turn(2); });
	const climate = tm.get_climate(); const exp = row.expected;
	test.assert([climate.sea_level,climate.pending,climate.progress] == exp.schedule,'Settled schedule');
	for (sample of exp.tiles) {
		const tile = tm.get_tile(sample[0],sample[1]);
		test.assert(tile.is_water == sample[2],'Changed coast and control tiles');
	}
	const focus = row.shore || !row.city ? tm.get_tile(21,67) : tm.get_tile(19,67);
	test.assert(focus.elevation == exp.height,'Game center in HUD metres');
	test.assert(#sizeof(focus.get_units()) == exp.occupants,'Live tile occupants');
	if (row.shore) { test.assert(focus.terraforming.farm == exp.farm && focus.terraforming.road == exp.road); }
	const base = tm.get_tile(19,67).get_base();
	test.assert(base != null && base.get_size() == exp.population && base.has_facility('PRESSURE_DOME') == exp.dome);
	test.assert(notices == exp.notices);
};

const minerals = (row) => {
	const points = #include('../default/game/ecology').points;
	for (entry of row.calls) {
		let load = 0;
		for (let bit = 0; bit < 21; bit++) {
			const tile = {is_land:true,terraforming:{farm:false,borehole:false}};
			tile.terraforming.farm = row.farms[bit];
			tile.terraforming.borehole = !row.farms[bit];
			load += points(tile,entry.worked[bit]);
		}
		const result = #js_call('game/ecology','compute',{schema:1,raw_minerals:entry.raw,terrain_load:load,
			clean_minerals_modifier:0,tech_ranking:entry.rank,planet:1,genejack:true,tree_farm:false,hybrid_forest:false,preserve:row.preserve});
		test.assert(load == entry.load);
		test.assert([result.adjusted_minerals,result.intermediate,result.damage] == entry.expected);
	}
};

const players = (game) => {
	const result = [];
	for (player of game.get_players()) {
		result :+ [player.id + 0, player.get_energy_state(), game.get_research_state(player.id), game.get_research_science(player.id)];
	}
	return result;
};

const bloom = (row) => {
	const f = prepare(row); const game = f.game; const tm = game.get_tm();
	const tile = tm.get_tile(20,62);
	const response = #include('../default/game/event/respond_to_ecology');
	f.with_write(() => { game.advance_turn(2); });
	const old_players = players(game);
	f.with_write(() => {
		tm.set_ecology_history(0,row.clean,0);
		if (row.damage > 0) {
			const request = {caller:0,data:{turn:game.get_turn(),damage:row.damage,roll:0,x:20,y:62}};
			request.game = game; request.data.base = tm.get_tile(19,67).get_base();
			test.assert(!#is_defined(response.validate(request)));
			response.apply(request);
		}
	});
	test.assert(#sizeof(old_players) == 7 && players(game) == old_players,'All seven research and treasury accounts after the response');
	const natives = tile.get_units();
	if (row.births == 2) {
		let first = natives[0]; let second = natives[1];
		if (first.id > second.id) { first = natives[1]; second = natives[0]; }
		test.assert(first.get_def().id == 'FungalTower' && second.get_def().id == 'MindWorms','Native design creation order');
	}
	test.assert(#sizeof(natives) == row.births,'Live neutral inventory');
	for (unit of natives) {
		test.assert(unit.planet_owned && unit.get_owner() == null && unit.morale == 1 && unit.health == 1.0);
	}
	for (step of row.followup) {
		if (step.turn > 2) { f.with_write(() => { game.advance_turn(step.turn); }); }
		test.assert(tm.get_ecology_history(0).accumulator == step.accumulator,'Per-turn ecology accumulator');
		for (entry of step.units) {
			const sight = tm.get_tile(entry[0],entry[1]); let found = false;
			for (unit of sight.get_units()) {
				if (unit.planet_owned && unit.get_def().id == (entry[2] == 19 ? 'FungalTower' : 'MindWorms')) {
					found = true; test.assert((unit.movement == 0.0) == (entry[2] == 19 || entry[3] == 3));
				}
			}
			test.assert(found,'Actual neutral actor at the expected coordinate');
		}
	}
	const history = tm.get_ecology_history(0);
	test.assert(tile.features.xenofungus == row.fungus && history.clean == row.expected_clean && history.accumulator == row.accumulator);
};
const edit = (f,row,action) => {
	const policy = #include('../default/game/event/edit_planet_terrain');
	const e = {caller:0,data:{action:action,x:row.center[0],y:row.center[1],seed:row.seed}};
	e.game = f.game;
	test.assert(!#is_defined(policy.validate(e)),'Valid editor terrain command');
	e.resolved = policy.resolve(e);
	f.with_write(() => { policy.apply(e); });
};
const editor_world = (row) => {
	const f = test.natural_startup_fixture(row.size[0],row.size[1],'flat-arid');
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'],'Citizen');
	f.configure_declared_world();
	return f;
};
const coast = (row) => {
	const f = editor_world(row); const tm = f.game.get_tm();
	const patches = [];
	for (cell of row.samples[0]) {
		patches :+ {x:cell[0],y:cell[1],canonical:{elevation:cell[2],is_water:cell[2] < 0},moisture:cell[3]};
	}
	f.with_write(() => { tm.apply_terrain(patches,[]); });
	for (let step = 1; step <= 2; step++) {
		edit(f,row,step == 1 ? 'raise' : 'lower');
		for (cell of row.samples[step]) {
			const tile = tm.get_tile(cell[0],cell[1]);
			test.assert(tile.elevation == cell[2] && tile.moisture == cell[3] && tile.is_water == (cell[2] < 0),'Selected coastal neighborhood');
		}
	}
};
const landmark = (row) => {
	const f = editor_world(row); const tm = f.game.get_tm();
	// Include surrounding ocean to detect footprints extending past the observed boundary.
	const patches = [];
	for (let y = 0; y <= 18; y++) {
		for (let x = y % 2; x < row.size[0]; x = x + 2) {
			patches :+ {x:x + 0,y:y + 0,canonical:{elevation:(0-1990),is_water:true}};
		}
	}
	f.with_write(() => { tm.apply_terrain(patches,[]); });
	edit(f,row,'place_sargasso'); const formed = {};
	test.assert(tm.get_landmark(row.center[0],row.center[1]) == 'New Sargasso','Named world caption');
	for (cell of row.points) {
		const tile = tm.get_tile(cell[0],cell[1]);
		test.assert(tile.is_water && tile.features.new_sargasso && tile.elevation == cell[2] && tile.features.xenofungus == cell[3],'Seeded landmark elevation and sea fungus ' + #to_string(cell[0]) + ',' + #to_string(cell[1]));
		const address = #to_string(cell[1] * row.size[0] + cell[0]); formed[address] = tile.elevation + 0;
	}
	let count = 0;
	for (patch of patches) { if (tm.get_tile(patch.x,patch.y).features.new_sargasso) { count++; } }
	test.assert(count == #sizeof(row.points),'Full footprint count');
	edit(f,row,'remove_sargasso');
	test.assert(tm.get_landmark(row.center[0],row.center[1]) == '','Removed world caption');
	for (cell of row.points) {
		const tile = tm.get_tile(cell[0],cell[1]);
		const address = #to_string(cell[1] * row.size[0] + cell[0]);
		test.assert(!tile.features.new_sargasso && !tile.features.xenofungus && tile.elevation == formed[address],'Removal preserves the shelf');
	}
};
const solar = (ignored) => {
	const f = editor_world({size:[12,12]}); const game = f.game; const tm = game.get_tm();
	const event = #include('../default/game/event/schedule_climate'); const notices = [];
	game.on('solar_flare',(e) => { notices :+ e.duration + 0; });
	const request = {caller:0,data:{pending:0,progress:0,increment:1,threshold:20,sunspots:2}}; request.game = game;
	f.with_write(() => { game.set_relationship(0,1,game.get_relationship(0,1),8); });
	test.assert(game.get_contacts() == [1]);
	f.with_write(() => { request.applied = event.apply(request); });
	test.assert(game.get_contacts() == [] && game.get_relationship(0,1) == 8);
	f.with_write(() => { event.rollback(request); });
	test.assert(game.get_contacts() == [1] && tm.get_climate().sunspots == 0);
	f.with_write(() => { event.apply(request); game.advance_turn(2); });
	test.assert(game.get_contacts() == [] && tm.get_climate().sunspots == 1);
	f.with_write(() => { game.advance_turn(3); });
	test.assert(game.get_contacts() == [1] && tm.get_climate().sunspots == 0 && notices == [2,2]);
	const natural = #include('../default/game/ecology').solar_upkeep;
	const solar_game = {get_turn:() => { return 25; },random:{get_int:(low,high) => { return low; }}};
	solar_game.get_tm = game.get_tm;
	solar_game.event = (name,data) => {
		const next = {caller:0}; next.game = game; next.data = data;
		test.assert(name == 'schedule_climate' && !#is_defined(event.validate(next)));
		f.with_write(() => { event.apply(next); });
	};
	natural(solar_game); natural(solar_game);
	test.assert(tm.get_climate().sunspots == 10 && notices == [2,2,10]);
};
const facilities = (ignored) => {
	const document = test.parse_smac_text('#FACILITIES\nTree Farm,12,1,Alpha\nHybrid Forest,16,2,Beta\n#END\n','rules');
	const definitions = []; const choices = []; let turn = null; let owned = false;
	const player = {id:0,get_production_choices:() => { return choices; }};
	const game = {is_master:() => { return true; },get_players:() => { return [player]; },on:(name,fn) => { turn = fn; },
		technologies:{has_tech:(tech,owner) => { return owned && tech == 1 && owner == 1; }},
		get:(key) => { return key == 'technologies_initialized' ? true : [{id:1,token:'Alpha'},{id:2,token:'Beta'}]; },
		event:(name,data) => { if (name == 'define_base_facility') { definitions :+ [data.id,data.def.cost]; } else { const choice = data.data; choices :+ choice; } }};
	#include('../default/game/facilities').configure_ecology(game,document);
	test.assert(definitions == [['TREE_FARM',120],['HYBRID_FOREST',160]]);
	turn({}); test.assert(#sizeof(choices) == 0); owned = true; turn({}); turn({});
	test.assert(#sizeof(choices) == 1 && choices[0].id == 'TREE_FARM');
};
const research_pressure = (ignored) => {
	const eco = #include('../default/game/ecology'); const worker = {is_land:true,terraforming:{borehole:true}};
	const base = {get_owner:() => { return {id:0,get_social_state:() => { return {ratings:[0,0,0,0,0,0,0,1]}; }}; },
		get_tile:() => { return worker; },get_workable_tiles:() => { return []; },has_facility:(name) => { return name == 'GENEJACK_FACTORY'; }};
	const counters = {ranking:0,discoveries:0};
	const game = {get_tm:() => { return {get_ecology_history:(id) => { return {clean:0}; }}; },get_research_counters:(id) => { return counters; }};
	test.assert(eco.damage(game,base,35) == 0);
	counters.discoveries = 2; test.assert(eco.damage(game,base,35) == 1);
	counters.ranking = 4; counters.discoveries = 0; test.assert(eco.damage(game,base,35) == 1);
};
const name_marker = (row) => {
	const f = editor_world({size:[40,80]}); const game = f.game; const tm = game.get_tm();
	const point = row.center; const label = () => { return tm.get_landmark(point[0],point[1]); };
	const accounts = players(game); const terrain = tm.get_terrain_state(point[0],point[1]); const actor = tm.get_tile(point[0],point[1]);
	const boundary = #include('./_ui_mocks'); const display = boundary.display(); const events = boundary.events();
	events.get_tm = game.get_tm; events.get_player = game.get_player; events.get_turn = game.get_turn;
	events.event = (command,data) => {
		const policy = #include('../default/game/event/set_landmark'); const e = {caller:0}; e.game = game; e.data = data;
		test.assert(command == 'set_landmark' && !#is_defined(policy.validate(e)));
		f.with_write(() => { policy.apply(e); });
	};
	const menu = {headers:[{source:'MAP',entries:[{label:'Name Landmark',source_index:13},{label:'Erase Landmark',source_index:14}]}],
		menus:{},close_all:() => {},selected_unit_id:null};
	menu.game = events; menu.selected_tile = actor;
	const p = {modules:{bottom_bar:{height:256}}}; p.modules.menu = menu; p.ui = display.ui; p.root = display.root; p.game = events;
	const manager = #include('../default/ui/parts/game/popup/popup'); p.modules.popup = manager;
	manager.available_popups = ['map_landmark']; manager.no_sliding = true; manager.init(p);
	#include('../default/ui/parts/game/menu/planet_editor')(menu,p);
	const open = (slot) => { const header = menu.headers[0]; const command = header.entries[slot]; command.open(); test.assert(manager.is_shown()); };
	const click = (text) => { display.find('button','text',text).emit('click',{}); };
	open(0); const field = display.find('input','value',''); field.value = row.name;
	test.assert(label() == row.expected[0]); click('OK'); test.assert(label() == row.expected[1]);
	const saved = f.world_terrain_snapshot();
	open(1); click('OK'); test.assert(label() == row.expected[2]);
	open(1); click('Yes'); click('OK'); test.assert(label() == row.expected[3]);
	test.assert(f.read_saved_landmark(saved,point[0],point[1]) == row.expected[4]);
	test.assert(tm.get_terrain_state(point[0],point[1]) == terrain && players(game) == accounts);
	display.root.remove();
};
return {sea:sea,minerals:minerals,bloom:bloom,coast:coast,landmark:landmark,name_marker:name_marker,solar:solar,facilities:facilities,research_pressure:research_pressure};
