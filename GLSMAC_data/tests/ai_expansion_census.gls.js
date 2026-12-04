// The arid census measures settlement independently of unexplained vehicle
// disappearances and native slot compaction. Start from an empty world.
const behavior = #include('./_behavior');
let f = null; let game = null; let original_cities = [];
const failures = [];
const steps = [{label:'planetfall',run:() => {
	f = test.natural_startup_fixture(40,80,'flat-arid'); game = f.game;
	#include('./_ai_opening_world')(f,true,test.economy_starting_sites);
	game.on('event_result',(e) => { if (!e.success) { failures :+ e.name + ''; } });
	f.initialize_single_player('GAIANS','Citizen');
	game.get_settings().global.rules.set_blind_research(true);
	game.get_settings().global.map.type = 'mapfile'; f.start_world();
	for (city of game.get_bm().get_bases()) {
		const tile = city.get_tile();
		original_cities :+ [city.id + 0,tile.x + 0,tile.y + 0];
	}
	test.assert(#sizeof(original_cities) == 7 && game.get_turn() == 1);
}}];
const year_step = (year) => {
	return {label:'MY' + #to_string(2100+year),run:() => {
		for (u of game.um.get_units()) {
			if (u.owner == 0 && u.needs_orders()) { game.event('unit_hold',{unit_id:u.id}); f.process_events(); }
		}
		game.event('complete_turn',{}); f.process_events();
		let report = game.get_research_report(0);
		while (report.stage > 0) {
			game.event('advance_research_report',{technology_id:report.technology_id,stage:report.stage,
				destination:report.stage == 1 ? 2 : (report.stage == 2 ? 3 : 0)});
			f.process_events();
			const next = game.get_research_report(0); test.assert(next.stage != report.stage); report = next;
		}
		test.assert(game.get_turn() == year && #sizeof(failures) == 0,'turn ' + #to_string(game.get_turn()) + ' failed ' + #to_string(failures));
		const cities = game.get_bm().get_bases();
		test.assert(#sizeof(cities) == #sizeof(original_cities));
		let pods = 0; let human_pods = 0;
		for (u of game.um.get_units()) {
			#print('W07_VEHICLE ' + #to_string(year) + ' ' + #to_string(u.owner + 1) + ' ' + u.get_def().name);
			if (u.def == 'ColonyPod') {
				if (u.owner == 0) { human_pods++; } else { pods++; }
			}
		}
		test.assert(pods == 0);
		for (city of cities) {
			const owner = city.get_owner(); const prod = city.get_production();
			let project = prod.choice_id + '';
			for (choice of owner.get_production_choices()) {
				if (choice.id == project && choice.name == 'Synthmetal Garrison') { project = 'SYNTHMETAL_SENTINELS'; }
				if (choice.id == project && choice.name == 'Scout Rover') { project = 'SCOUT_ROVER'; }
			}
			const tile = city.get_tile();
			test.assert([city.id,tile.x,tile.y] == original_cities[owner.id] && city.get_size() == 1);
			#print('W07_CENSUS ' + #to_string(year) + ' ' + #to_string(owner.id + 1) + ' ' + #to_string(city.get_size()) +
				' ' + project + ' ' + #to_string(prod.minerals));
			if (owner.id == 2 || owner.id == 5) { test.assert(prod.choice_id == 'COLONY_POD' && prod.minerals == year + 4); }
		}
		#print('W07_PODS ' + #to_string(year) + ' ' + #to_string(human_pods) + ' ' + #to_string(pods));
		if (year == 32) { test.assert(human_pods == 1); f.retire(); }
	}};
};
for (let year = 2; year <= 32; year++) { steps :+ year_step(year); }
behavior.scenario_staged('Rival settlement on an arid world through MY2132',steps);
