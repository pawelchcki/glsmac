const behavior = #include('./_behavior');
const replay = #include('./_base_facility_replay');
for (permanent of [false,true]) {
	behavior.scenario('last-base conquest and restart setting ' + #to_string(permanent), () => {
		const r = replay.capture(permanent); #print('BASE_CITY_REPLAY capture-' + #to_string(permanent) + ' ' + #json_text_exact(r));
		test.assert(r.city == [12,8] && r.owner == 2 && r.former_owner == 3 && r.turns == 50);
		test.assert(r.population == 1 && r.minerals == 0 && !r.hq && r.node);
		test.assert(r.faction_count == 7 && r.credits == [29,10] && r.alive == !permanent);
		test.assert(r.counts[2] == (permanent ? 0 : 4) && r.colocated);
		test.assert(r.inventory.pods == (permanent ? 0 : 2) && r.inventory.formers == (permanent ? 0 : 1) && r.inventory.scouts == (permanent ? 0 : 1));
	});
}
for (install of [false,true]) {
	behavior.scenario('paid and faction-granted upkeep ' + #to_string(install), () => {
		const r = replay.maintenance(install); #print('BASE_CITY_REPLAY maintenance-' + #to_string(install) + ' ' + #json_text_exact(r));
		test.assert(r.grants == [true,true] && r.opening == 0 && r.exempt == 0);
		test.assert(r.fee == (install ? 1 : 0) && r.credits == (install ? 10 : 11) && r.undone);
	});
}
behavior.scenario('a manual move transfers an undefended city on accepted arrival', () => {
	const f = replay.fixture(); const game = f.game; const gaia = game.get_player(0); const hive = game.get_player(1);
	game.get_settings().global.rules.set_do_or_die(true); f.enable_movement();
	f.relationship_flags(0,1,24,true); f.relationship_flags(1,0,24,true);
	const center = game.tm.get_tile(12,8); const approach = game.tm.get_tile(11,7); let target = null; let reserve = null; let scout = null;
	f.with_write(() => {
		target = game.bm.spawn_base(hive,center,{facilities:['HEADQUARTERS']});
		reserve = game.bm.spawn_base(hive,game.tm.get_tile(18,8),{facilities:[]});
		target.create_pop({type:'DOCTOR'}); target.create_pop({type:'DOCTOR'}); reserve.create_pop({type:'DOCTOR'});
		const data = {def:'ScoutPatrol',morale:1,health:1.0}; data.owner = gaia; data.tile = approach; scout = game.um.spawn_unit(data);
	});
	const step = {}; step.unit = scout; step.tile = center;
	const quote = {caller:0}; quote.data = step; quote.game = game;
	test.assert(!#is_defined(#include('../default/game/event/move_unit').validate(quote)) && target.get_owner().id == 1);
	game.event('move_unit',step); f.process_events();
	test.assert(scout.get_tile() == approach && target.get_owner().id == 1 && target.get_size() == 2);
	f.finish_unit_move(scout.id);
	test.assert(scout.get_tile() == center && target.get_owner().id == 0 && target.get_size() == 1 && game.get_turn() == 1);
	test.assert(!target.has_facility('HEADQUARTERS') && reserve.has_facility('HEADQUARTERS') && hive.is_alive());
	f.retire();
});
behavior.scenario('rival nutrient accumulation, population growth, and new worker assignment', () => {
	const rows = replay.growth(); #print('BASE_CITY_REPLAY growth ' + #json_text_exact(rows));
	test.assert(rows[7] == [1,21,5,2,3,2,[[12,8],[13,7]]]);
	test.assert(rows[8] == [2,4,8,4,3,2,[[12,8],[13,7],[14,8]]]);
});
behavior.scenario('two headquarters relocations through native production', () => {
	const f = replay.fixture(); const game = f.game; const owner = game.get_player(0);
	const snapshots = {}; let first = null; let second = null;
	const installation = (city) => { return [city.has_facility('HEADQUARTERS'),#sizeof(city.get_production_queue())]; };
	const order = (city) => {
		const current = city.get_production(); let cost = 0;
		for (entry of city.get_production_choices(true)) { if (entry.id == current.choice_id) { cost = entry.cost + 0; } }
		return [current.choice_id + '',current.minerals + 0,cost];
	};
	f.with_write(() => {
		owner.add_production_choice('HEADQUARTERS',{type:'facility',id:'HEADQUARTERS'});
		owner.add_production_choice('STOCKPILE_ENERGY',{type:'custom',render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1}});
		owner.add_production_choice('FORMERS',{type:'unit',id:'Formers',cost:20,cost_rows:2,population_cost:0});
		first = game.bm.spawn_base(owner,game.tm.get_tile(0,0),{facilities:['HEADQUARTERS']});
		second = game.bm.spawn_base(owner,game.tm.get_tile(6,0),{facilities:[]});
		first.create_pop({type:'DOCTOR'}); second.create_pop({type:'DOCTOR'});
		snapshots.before = [installation(first),installation(second)];
		first.restore_production({choice_id:'FORMERS',minerals:12,last_processed_turn:1},'');
		second.select_production('HEADQUARTERS');
		second.restore_production({choice_id:'HEADQUARTERS',minerals:10,last_processed_turn:1},'');
		snapshots.start = [order(first),order(second)];
		second.restore_production({choice_id:'HEADQUARTERS',minerals:51,last_processed_turn:1},'');
		snapshots.ready = [order(first),order(second)];
		f.set_declared_turn(2); second.process_production(2,2); first.process_production(2,2);
		test.assert(second.has_facility('HEADQUARTERS') && !first.has_facility('HEADQUARTERS'));
		snapshots.after = [installation(first),installation(second)]; snapshots.orders = [order(first),order(second)];
		test.assert(second.get_production().choice_id == 'STOCKPILE_ENERGY' && second.get_production().minerals == 0);
		first.select_production('HEADQUARTERS'); f.set_declared_turn(3);
		const receipt = first.process_production(3,51); test.assert(first.has_facility('HEADQUARTERS') && !second.has_facility('HEADQUARTERS'));
		first.restore_production(receipt.previous,receipt.added_facility); test.assert(second.has_facility('HEADQUARTERS') && !first.has_facility('HEADQUARTERS'));
	});
	#print('BASE_CITY_REPLAY headquarters ' + #json_text_exact(snapshots)); f.retire();
});

behavior.scenario('rival facility cost, installation, new intake and follow-up project', () => {
	const result = replay.completion(); #print('BASE_CITY_REPLAY completion ' + #json_text_exact(result));
	test.assert(result.stock == 2 && result.project == 'COLONY_POD' && result.installed);
	test.assert(result.delta == [1,1,1]);
});
behavior.scenario('University builds a Scout before selecting Tanks and switching to Formers', () => {
	const r = replay.selection(); #print('BASE_CITY_REPLAY selection ' + #json_text_exact(r));
	test.assert(r.born && r.rows[2] == ['RECYCLING_TANKS',1,false] && r.rows[5] == ['FORMERS',13,false]);
});
behavior.scenario('installed facility catalog keeps source prerequisites, fees, grants and single definitions', () => {
	const rules = #include('../default/game/facilities');
	const document = test.parse_smac_text('#FACILITIES\nHeadquarters,5,0,None\nThe Human Genome Project,20,0,Bio\nRecycling Tanks,4,0,Bio\nNetwork Node,8,1,Bio\n#END\n','rules');
	const definitions = {}; let catalog = null;
	const game = {set:(key,value) => { catalog = value; },get:(key) => { return [{token:'Bio',id:3}]; },on:(name,fn) => {},
		event:(name,data) => { test.assert(!#is_defined(definitions[data.id])); definitions[data.id] = data.def; }};
	rules.configure_ecology(game,document,{UNIVERSITY:[4]}); rules.define(game,catalog);
	test.assert(definitions.NETWORK_NODE.maintenance == 1 && definitions.NETWORK_NODE.grants == ['UNIVERSITY']);
	test.assert(definitions.HUMAN_GENOME_PROJECT.prerequisite == 3 && definitions.HEADQUARTERS.cost_rows == 5);
	test.assert(definitions.RECYCLING_TANKS.cost_rows == 4 && definitions.PRESSURE_DOME.cost_rows == 8);
});

behavior.scenario('Transit founding and Genome talents apply across the owning faction', () => {
	const f = replay.fixture(); const game = f.game; const owner = game.get_player(0);
	const psych = #include('../default/game/base_psych'); const choose = #include('../default/game/colony').choose_citizen;
	f.with_write(() => {
		for (project of ['PLANETARY_TRANSIT_SYSTEM','HUMAN_GENOME_PROJECT']) { replay.define(game,project,0,[]); }
		game.bm.spawn_base(owner,game.tm.get_tile(0,0),{facilities:['PLANETARY_TRANSIT_SYSTEM','HUMAN_GENOME_PROJECT']});
		const tile = game.tm.get_tile(12,8); const unit = {def:'ColonyPod',morale:1,health:1.0}; unit.owner = owner; unit.tile = tile;
		const pod_id = game.um.spawn_unit(unit).id + 0;
		const receipt = game.found_base(pod_id,0,(city) => { return choose(game,city,false); });
		const city = tile.get_base();
		test.assert(city.get_size() == 3 && #sizeof(city.get_worked_tiles()) == 3);
		const mood = psych(city); test.assert(mood.talents == 1 && mood.facilities == 1 && mood.drones == 0);
		const assignments = city.get_worked_tiles();
		game.rollback_found_base(receipt); test.assert(tile.get_base() == null && game.um.has_unit(pod_id));
		for (worked of assignments) { test.assert(!worked.has('working_pop')); }
	}); f.retire();
});

behavior.scenario('Security Chief projects the two last-city notices', () => {
	const notices = #include('../default/ui/parts/game/popup/planet_notice'); const handlers = {}; const labels = [];
	const header = {}; const button = {on:(event,fn) => {}}; const window = {listen:(game,id,fn) => { handlers[id] = fn; }};
	const body = {text:(props) => { labels :+ props; return props; },button:(props) => { return button; }};
	const p = {create:(title,w,h,make) => { make(body,(value) => {}); const result = {}; result.el = window; result.header_text = header; return result; }};
	const factions = [{id:'HIVE',identity:['Yang','Human Hive','Hive','','Chairman','']},{id:'UNIVERSITY',identity:['Zakharov','University of Planet','University','','Provost','']}];
	p.game = {get:(key) => { return {UNIVERSITY:'M'}; },get_player:(id) => { return {get_faction:() => { return factions[id]; }}; }};
	let shown = ''; notices.init(p); notices.attach(p,{show:(id) => { shown = id; }});
	handlers.faction_eradicated({victor:0,defeated:1,restart:true});
	test.assert(header.text == 'Security Chief' && shown == 'planet_notice');
	test.assert(labels[0].text == 'The Hive has eradicated the University! Provost Zakharov and his' && labels[1].text == 'staff have escaped in a Colony Pod.');
	handlers.faction_eradicated({victor:0,defeated:1,restart:false});
	test.assert(labels[0].text == 'The Hive has eradicated the University! Provost Zakharov has' && labels[1].text == 'been captured and interrogated.');
});
