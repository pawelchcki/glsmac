const f = test.natural_startup_fixture(40,80,'flat-arid');
const game = f.game; const ridge = profile == 'ai-rival-founding-v1';
const sources = #include('./_natural_first_city_sources_fixture')({text_profile:''});
if (ridge) {
	const lines = #split(sources.sources['hive.txt'],'\n'); lines[2] = lines[2] + ',UNIT,0';
	let value = ''; for (line of lines) { value += line + '\n'; }
	sources.sources['hive.txt'] = value; sources.reload();
}
#include('./_natural_startup_mechanics')(f,sources);
f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'],'Citizen');
f.configure_declared_world(); f.enable_movement();
#include('../default/game/computer_colony').configure(game);
const owners = game.get_players(); const homes = [];
const tm = game.get_tm();
for (p of owners) {
	const xy = capitals[p.id]; const site = tm.get_tile(xy[0],xy[1]);
	game.event('add_production_choice',{player:p,id:'COLONY_POD',data:{type:'unit',id:'ColonyPod',cost:30,cost_rows:3,population_cost:1}});
	game.event('add_production_choice',{player:p,id:'SCOUT_PATROL',data:{type:'unit',id:'ScoutPatrol',cost:10,cost_rows:1,population_cost:0}});
	game.event('spawn_base',{owner:p,tile:site,facilities:['HEADQUARTERS']});
	game.event('spawn_unit',{owner:p,tile:site,type:'ScoutPatrol',morale:1,health:1.0}); f.process_events();
	homes :+ site.get_base();
}
if (ridge) {
	const grants = game.get('starting_colony_pods'); test.assert(grants.HIVE == 1 && grants.GAIANS == 0);
	const hq = homes[1]; const hive = owners[1];
	game.event('spawn_unit',{owner:hive,tile:hq.get_tile(),type:'ColonyPod',morale:1,health:1.0}); f.process_events();
	const patches = [];
	for (r of climate) {
		const flags = tm.get_terraforming(r[0],r[1]); flags.farm = true;
		patches :+ {x:r[0]+0,y:r[1]+0,moisture:r[2]+0,terraforming:flags};
	}
	f.with_write(() => { tm.apply_terrain(patches,[]); });
}
const launch = (p,credits) => {
	// Isolate the native production boundary using the measured preceding
	// mineral store and two citizens. Earlier city income is outside this replay.
	const base = homes[p.id]; let cost = 0;
	for (choice of p.get_production_choices()) { if (choice.id == 'COLONY_POD') { cost = choice.cost + 0; } }
	f.with_write(() => {
		while (base.get_size() < 2) { base.create_pop({type:'DOCTOR'}); }
		base.restore_production({choice_id:'COLONY_POD',minerals:credits + 0,last_processed_turn:game.get_turn() - 1},'');
	});
	game.event('process_base_production',{base:base,turn_id:game.get_turn() + 0,minerals:cost - credits + 2});
	f.process_events();
	test.assert(base.get_size() == 1 && base.get_production().minerals == 2,'production charges one citizen, retains excess minerals');
	test.assert(base.get_production().choice_id == (p.get_faction().id == 'HIVE' ? 'COLONY_POD' : 'SCOUT_PATROL'));
};
for (ref of checkpoints) {
	while (game.get_turn() < ref.turn) { f.with_write(() => { game.advance_turn(game.get_turn() + 1); }); f.process_events(); }
	if (!ridge && ref.turn == 9) { launch(owners[1],26); }
	if (!ridge && ref.turn == 10) { launch(owners[2],29); launch(owners[6],29); }
	const pods = game.um.get_units_of_type('ColonyPod');
	for (pod of pods) { if (pod.get_tile().is_locked()) { f.finish_unit_move(pod.id); } }
	f.process_events();
	test.assert(#sizeof(game.bm.get_bases()) == #sizeof(ref.cities), 'all tracked base identities');
	for (city of ref.cities) {
		const tile = tm.get_tile(city[1],city[2]); const live = tile.get_base();
		test.assert(tile.is_land && live != null && live.get_owner().id == city[0],'city tile and owner');
	}
	test.assert(#sizeof(pods) == #sizeof(ref.pods), 'all colony actors');
	for (wanted of ref.pods) {
		let actor = null; for (pod of pods) { if (pod.owner == wanted[0]) { actor = pod; } }
		test.assert(actor != null && #round((1.0 - actor.health) * 100.0) == wanted[6],'live Pod damage');
		if (!ridge) {
			test.assert(wanted[4] == 0 && actor.get_order() == 'NO_ORDERS','settled produced Pod order');
			test.assert(#round(3.0 * (actor.get_def().movement_per_turn - actor.movement)) == wanted[5],'Pod movement spent in thirds');
		}
		const site = actor.get_tile(); const home = homes[wanted[0]];
		test.assert(actor.get_production_home() == (wanted[3] < 0 ? 0 : home.id),'native production home');
		test.assert(site.x == wanted[1] && site.y == wanted[2],'Pod owner ' + #to_string(wanted[0]) + ' MY' + #to_string(2100+ref.turn) + ' at ' + #to_string(site.x) + ',' + #to_string(site.y));
	}
	if (ridge && ref.turn == 4) {
		const founded = tm.get_tile(8,68).get_base();
		test.assert(founded.get_size() == 1 && founded.get('accumulated_nutrients') == 0);
		const citizens = founded.get_pops(); test.assert(citizens[0].get_type() == 'WORKER','new citizen is ' + citizens[0].get_type());
		test.assert(founded.get_production().minerals == 10 && founded.get_production().choice_id == 'SCOUT_PATROL','initial project ' + #to_string(founded.get_production()));
		test.assert(#sizeof(game.um.get_units_of_type('ScoutPatrol')) == 7,'other seven vehicles survive');
	}
	#print('COLONY_CHECKPOINT ' + ref.action);
}
