return (behavior, last_year) => {
	const finish = #typeof(last_year) == 'Int' ? last_year : 9;
	let f = null; let game = null; const failures = [];
	const record = (year) => {
		test.assert(game.get_turn() == year && #sizeof(failures) == 0,'turn ' + #to_string(year) + ' failed ' + #to_string(failures));
		for (city of game.bm.get_bases()) {
			const p = city.get_owner(); const prod = city.get_production(); const slot = p.id + 1;
			const rs = game.get_research_state(p.id); const science = game.get_research_science(p.id);
			let owned = ''; for (let id = 0; id < 89; id++) { if (game.technologies.has_tech(id,slot)) { owned += #to_string(id) + ','; } }
			let name = prod.choice_id + ''; for (choice of p.get_production_choices()) {
				if (choice.id == name && choice.name == 'Synthmetal Garrison') { name = 'SYNTHMETAL_SENTINELS'; }
				if (choice.id == name && choice.name == 'Scout Rover') { name = 'SCOUT_ROVER'; }
			}
			const social = p.get_social_state();
			const workers = city.get_worked_tiles();
			const center = city.get_tile();
			let worked_mask = 1;
			for (tile of workers) {
				let bit = 2; let found = false;
				for (neighbor of [center.get_NE(),center.get_E(),center.get_SE(),center.get_S(),center.get_SW(),center.get_W(),center.get_NW(),center.get_N()]) {
					if (neighbor == tile) { worked_mask += bit; found = true; break; }
					bit *= 2;
				}
				test.assert(found,'Opening census contains a Worker outside the measured inner ring');
			}
			const stock = city.get('accumulated_nutrients');
			#print('W07_LEDGER ' + #to_string(year) + ' ' + #to_string(slot) + ' ' + name + ' ' + #to_string(prod.minerals) +
				' ' + #to_string(rs.target_id) + ' ' + #to_string(science.accumulated) + ' ' + owned + ' ' + #to_string(p.get_energy_state().credits) +
				' ' + #to_string(social.pending_models[1]) + ' ' + #to_string(social.models[1]) +
				' ' + #to_string(stock) + ' ' + #to_string(#sizeof(workers)) + ' ' + #to_string(worked_mask));
		}
		if (#is_defined(test.economy_starting_sites)) {
			for (u of game.um.get_units()) {
				#print('ECONOMY_UNIT ' + #to_string(year) + ' ' + #to_string(u.owner + 1) + ' ' + u.get_def().name);
				if (u.def == 'ScoutPatrol') {
					const tile = u.get_tile();
					#print('PATROL_TILE ' + #to_string(year) + ' ' + #to_string(u.owner + 1) + ' ' +
						#to_string(tile.x) + ' ' + #to_string(tile.y));
				}
			}
		}
	};
	const steps = [{label:'planetfall',run:() => {
		f = test.natural_startup_fixture(40,80,'flat-arid'); game = f.game;
		#include('./_ai_opening_world')(f,true,test.economy_starting_sites);
		game.on('event_result',(e) => { if (!e.success) { failures :+ e.name + ''; } });
		f.initialize_single_player('GAIANS','Citizen');
		game.get_settings().global.rules.set_blind_research(true);
		game.get_settings().global.map.type = 'mapfile'; f.start_world(); record(1);
	}}];
	const step = (year) => { return {label:'MY' + #to_string(2100 + year),run:() => {
		if (#is_defined(test.economy_starting_sites)) {
			for (u of game.um.get_units()) {
				if (u.owner == 0 && u.needs_orders()) { game.event('unit_hold',{unit_id:u.id}); f.process_events(); }
			}
		}
		if (#is_defined(test.economy_before_round)) { test.economy_before_round(f,year); }
		game.event('complete_turn',{}); f.process_events();
		let report = game.get_research_report(0);
		while (report.stage > 0) {
			game.event('advance_research_report',{technology_id:report.technology_id + 0,stage:report.stage + 0,
				destination:report.stage == 1 ? 2 : (report.stage == 2 ? 3 : 0)});
			f.process_events(); const next = game.get_research_report(0);
			test.assert(next.stage != report.stage); report = next;
		}
		record(year);
		if (#is_defined(test.economy_after_round)) { test.economy_after_round(f,year); }
		if (year == finish) { f.retire(); }
	}}; };
	for (let year = 2; year <= finish; year++) { steps :+ step(year); }
	behavior.scenario_staged('Seven capital projects and owner research ledgers through MY' + #to_string(2100 + finish),steps);
};
