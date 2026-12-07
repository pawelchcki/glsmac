return (rival_case, sites, sabotage) => {
	const f = test.natural_startup_fixture(40,80,'flat-arid');
	const game = f.game;
	const sources = #include('./_natural_first_city_sources_fixture')({text_profile:''});
	// Supply the documented faction bonus and a compact prototype source. The
	// production parser, unit definition and grants table consume both declarations.
	const component_rows = #split(#include('./_startup_unit_rules_fixture').source,'\n');
	component_rows[1] = '7';
	let components = '';
	for (line of component_rows) {
		if (line == '#CHASSIS') {
			for (let i = 3; i < 6; i++) { components += 'Reserved,Infantry,Gun,Scout,3,0,0,None,-1,00000000000000000000000000\n'; }
			components += 'Probe Team,Infantry,Probe,Scout,11,0,0,InfNet,-1,00000000000000000000000000\n';
		}
		components += line + '\n';
	}
	sources.unit_document = test.parse_smac_text(components,'rules');
	const file = rival_case ? 'hive.txt' : 'gaians.txt';
	const lines = #split(sources.sources[file],'\n'); lines[2] = lines[2] + ',UNIT,6';
	let source = ''; for (line of lines) { source += line + '\n'; }
	sources.sources[file] = source; sources.reload();
	#include('./_natural_startup_mechanics')(f,sources);
	const factions = ['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'];
	f.initialize_declared_players(factions,'Citizen'); f.configure_declared_world();
	const players = game.get_players();
	const grants = game.get('starting_probe_teams');
	test.assert(grants[rival_case ? 'HIVE' : 'GAIANS'] == 1, 'faction source grants declared prototype');
	game.set('technology_rules',[{id:6,name:'Centauri Ecology'},{id:43,name:'Doctrine: Loyalty'}]);
	const owner = rival_case ? 1 : 0;
	const tile = (point) => { return game.tm.get_tile(point[0],point[1]); };
	if (sabotage) {
		game.event('define_base_facility',{id:'PERIMETER_DEFENSE',def:{name:'Perimeter Defense',description:'Defense',hint:'Defense',cost_rows:5,cost:50,
			render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1}}});
		f.process_events();
	}
	const city = (id, point) => {
		const facilities = ['HEADQUARTERS'];
		if (sabotage && id == 1) { facilities :+ 'PERIMETER_DEFENSE'; }
		const args = {owner:players[id],tile:tile(point),facilities:facilities};
		if (sabotage) { const cities = ['Gaia\'s Landing','The Hive','University Base','Morgan Industries','Sparta Command','New Jerusalem','U.N. Headquarters']; args.name = cities[id] + ''; }
		game.event('spawn_base',args);
		f.process_events();
		return tile(point).get_base();
	};
	const gaia = city(0, sites.gaia);
	const hive = city(1, sites.hive_home);
	if (sabotage) {
		f.with_write(() => {
			hive.get_owner().add_production_choice('SCOUT_PATROL',{type:'unit',id:'ScoutPatrol',cost:10,cost_rows:1,population_cost:0});
			hive.select_production('SCOUT_PATROL');
			const stock = hive.get_production(); stock.minerals = 5; hive.restore_production(stock,'');
		});
	}
	const victim = rival_case ? gaia : hive;
	const scout = (id,point) => {
		game.event('spawn_unit',{owner:players[id],type:'ScoutPatrol',tile:tile(point),morale:1,health:1.0});
		f.process_events();
	};
	scout(0, rival_case ? sites.gaian_scout : sites.gaia); scout(1,sites.hive_home);
	const spawn_probe = (point) => {
		game.event('spawn_unit',{owner:players[owner],type:'ProbeTeam',tile:tile(point),morale:1,health:1.0});
		f.process_events();
		for (unit of tile(point).get_units()) { if (unit.def == 'ProbeTeam') { return unit.id + 0; } }
		throw Error('Probe not spawned');
	};
	if (sabotage) {
		let other = 2;
		for (point of sites.other) { city(other,point); scout(other,point); other++; }
	}
	let unit_id = spawn_probe(rival_case ? sites.hive_home : sites.probe_adjacent);
	const tech = rival_case ? 6 : 43;
	f.with_write(() => {
		game.technologies.set(6,[(0 - 1),(0 - 1)],2,[0,0,0,0]);
		game.technologies.set(43,[(0 - 1),(0 - 1)],4,[0,0,0,0]);
	});
	const operations = #include('../default/game/probe_operations');
	const send = (action) => {
		const args = {action:action,unit_id:unit_id + 0,base_id:victim.id + 0,turn:game.get_turn() + 0};
		const event = {caller:0,data:args}; event.game = game;
		const error = operations.validate(event);
		if (#is_defined(error)) { throw Error(action + ': ' + error); }
		game.event('probe_operations',args); f.process_events();
	};
	const popup = #include('../default/ui/parts/game/popup/probe_operations');
	let shown = false; let respond = null; let controls = []; let messages = []; let selected = null;
	const element = {listen:(sender,name,fn) => { sender.on(name,fn); }};
	const body = {
		clear:() => { controls = []; messages = []; }, text:(data) => { messages :+ (data.text + ''); },
		button:(properties) => {
			const button = {}; button.name = properties.text + '';
			button.on = (name,fn) => { button.click = fn; };
			controls :+ button; return button;
		},
	};
	const pp = {create:(title,w,h,make) => {
		make(body,(answer) => { shown = false; popup.on_hide(); respond(answer); });
		return {el:element,header_text:{}};
	}};
	pp.game = game;
	if (sabotage) {
		pp.game = {get:game.get,on:game.on,event:game.event,get_um:game.get_um,get_player:game.get_player,select_unit:(unit) => { selected = unit.id + 0; game.select_unit(unit); }};
	}
	const window = popup.init(pp);
	const manager = {popups:{probe_operations:{el:element}},is_shown:() => { return shown; },
		set:(id,state) => { popup.set(state); },show:(id,complete) => { shown = true; respond = complete; popup.on_show(); }};
	popup.attach(pp,manager);
	const acknowledge = () => {
		test.assert(shown,'probe report mounted'); window.on_keydown({code:'ENTER',modifiers:{}}); f.process_events();
	};
	const result = {id:unit_id + 0,tech:tech + 0,send:send,acknowledge:acknowledge,spawn_probe:spawn_probe,tile:tile,
		selected:() => { return selected; },shown:() => { return shown; },controls:() => { return controls; },messages:() => { return messages; }};
	result.f = f; result.game = game; result.victim = victim; result.popup = popup; result.operations = operations;
	return result;
};
