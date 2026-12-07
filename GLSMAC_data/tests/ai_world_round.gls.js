// Exercise the normal create-world path. Only the installed declarations and
// terrain are supplied. The world generator owns the placement and population.
const behavior = #include('./_behavior');
const run = (difficulty) => {
	const f = test.natural_startup_fixture(40,80,'flat-arid');
	const game = f.game;
	#include('./_ai_opening_world')(f,true);
	f.initialize_single_player('GAIANS',difficulty);
	game.get_settings().global.rules.set_blind_research(true);
	game.get_settings().global.map.type = 'mapfile';
	const failures = [];
	game.on('event_result',(e) => { if (!e.success) { failures :+ e.name + ''; } });
	f.start_world();
	test.assert(#sizeof(failures) == 0,'world initialization failed ' + #to_string(failures));
	const cities = game.bm.get_bases(); test.assert(#sizeof(cities) == 7);
	const techs = [6,43,2,1,5,4,0];
	const aliases = {GAIANS:'GAIANS',HIVE:'HIVE',UNIVERSITY:'UNIV',MORGANITES:'MORGAN',
		SPARTANS:'SPARTANS',BELIEVERS:'BELIEVE',PEACEKEEPERS:'PEACE'};
	const owners = game.get_players(); test.assert(#sizeof(owners) == 7);
	for (p of owners) {
		const slot = p.id + 1; const faction = p.get_faction().id; const token = aliases[faction];
		const cq = cities[p.id]; const prod = cq.get_production(); const tile = cq.get_tile();
		test.assert(cq.get_owner().id == p.id && cq.has_facility('HEADQUARTERS') && cq.get_size() == 1);
		test.assert(prod.choice_id == (slot == 1 ? 'FORMERS' : 'SCOUT_PATROL'));
		const at = tile.get_units(); test.assert(#sizeof(at) == (difficulty == 'Citizen' ? 1 : 2));
		for (u of at) {
			test.assert(u.owner == p.id && u.get_order() == 'NO_ORDERS');
			#print('W07_UNIT ' + difficulty + ' ' + #to_string(slot) + ' ' + u.def);
		}
		let owned = 0;
		for (let id = 0; id < 89; id++) { if (game.technologies.has_tech(id,slot)) { owned++; test.assert(id == techs[p.id]); } }
		test.assert(owned == 1);
		#print('W07_CITY ' + difficulty + ' ' + #to_string(slot) + ' ' + token + ' ' + p.type + ' ' + prod.choice_id +
			' ' + #to_string(prod.minerals) + ' ' + #to_string(techs[p.id]) + ' ' + #to_string(p.get_energy_state().credits));
	}
	const phases = [];
	const capture = (name) => {
		game.on(name,(e) => {
			phases :+ name;
			#print('W07_PHASE ' + difficulty + ' ' + name + ' ' + #to_string(e.slot) + ' ' + #to_string(e.turn));
		});
	};
	const sample = (kind,slot) => {
		const prod = cities[slot - 1].get_production();
		#print('W07_PRODUCTION ' + difficulty + ' ' + kind + ' ' + #to_string(slot) + ' ' + prod.choice_id + ' ' + #to_string(prod.minerals));
	};
	game.on('faction_upkeep',(e) => { if (e.slot > 0) { sample('production-entry',e.slot); } });
	game.on('event_result',(e) => {
		if (e.success && e.name == 'process_base_production') { sample('production-return',game.get_active_faction_slot()); }
	});
	game.on('rival_project_committed',(e) => { sample('commit-return',e.player_id + 1); });
	capture('faction_upkeep'); capture('enemy_turn'); capture('turn_upkeep');
	game.event('complete_turn',{}); f.process_events();
	test.assert(game.get_turn() == 2 && #sizeof(phases) == 16 && #sizeof(failures) == 0,
		'turn ' + #to_string(game.get_turn()) + ' phases ' + #to_string(phases) + ' failed ' + #to_string(failures));
	for (p of owners) {
		test.assert(game.is_turn_complete(p.id) == (p.type == 'computer'));
		const prod = cities[p.id].get_production();
		let project = prod.choice_id + '';
		for (choice of p.get_production_choices()) {
			if (choice.id == project && choice.name == 'Synthmetal Garrison') { project = 'SYNTHMETAL_SENTINELS'; }
		}
		let owned = ''; for (let id = 0; id < 89; id++) { if (game.technologies.has_tech(id,p.id+1)) { owned += #to_string(id) + ','; } }
		#print('W07_SETTLED ' + difficulty + ' ' + #to_string(p.id+1) + ' ' + project + ' ' + #to_string(prod.minerals) +
			' ' + #to_string(game.get_research_state(p.id).target_id) + ' ' + #to_string(game.get_research_science(p.id).accumulated) + ' ' + owned);
	}
	f.retire();
};
const rejected_choice = () => {
	const f = test.natural_startup_fixture(16,16,'flat-arid'); const game = f.game;
	#include('./_ai_opening_world')(f);
	f.initialize_single_player('GAIANS','Citizen');
	game.get_settings().global.map.type = 'mapfile'; f.start_world();
	const cities = game.bm.get_bases(); const scouts = cities[0].get_tile().get_units();
	const human = scouts[0]; const rejected = [];
	game.on('event_result',(e) => { if (!e.success) { rejected :+ e.name + ''; } });
	game.on('rival_project_committed',(e) => {
		if (e.player_id == 1) {
			game.event('unit_hold',{unit_id:human.id});
			throw Error('Reject this choice before its children commit');
		}
	});
	game.event('complete_turn',{}); f.process_events();
	test.assert(rejected == ['computer_base_production'] && game.get_turn() == 2);
	test.assert(cities[1].get_production().choice_id == 'SCOUT_PATROL' && cities[1].get_production().minerals == 6);
	test.assert(human.get_order() == 'NO_ORDERS' && cities[2].get_production().choice_id == 'COLONY_POD');
	f.retire();
};
behavior.group_staged([
	{name:'seven stock capitals and first ordered round at Citizen',run:() => { run('Citizen'); }},
	{name:'seven stock capitals and first ordered round at Transcend',run:() => { run('Transcend'); }},
	{name:'a rejected rival choice leaves its children uncommitted',run:rejected_choice},
]);
