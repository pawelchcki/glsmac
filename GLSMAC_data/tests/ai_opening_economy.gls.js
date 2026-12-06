const behavior = #include('./_behavior');
const fixture = #include('./_computer_production_fixture');

for (flags of [0,8,24]) {
	const relationship = flags + 0;
	behavior.scenario('Hive capital upkeep and second-round retool with relationship ' + #to_string(relationship), () => {
		const f = fixture(true); const game = f.game;
		f.with_write(() => {
			f.computer.add_production_choice('SCOUT_PATROL',{type:'unit',id:'ScoutPatrol',cost:10,cost_rows:1,population_cost:0});
			f.base.restore_production({choice_id:'SCOUT_PATROL',minerals:5,last_processed_turn:1},'');
			game.set_relationship(0,1,game.get_relationship(0,1),relationship);
			game.set_relationship(1,0,game.get_relationship(1,0),relationship);
		});
		f.set_declared_research(1,[],(0 - 1),0);
		f.advance();
		const first = f.base.get_production();
		#print('W07_HIVE ' + #to_string(relationship) + ' 2 ' + first.choice_id + ' ' + #to_string(first.minerals));
		test.assert(f.failures == [] && first.minerals == 6 && first.choice_id == (relationship == 24 ? 'SCOUT_PATROL' : 'COLONY_POD'));
		f.advance();
		const second = f.base.get_production();
		#print('W07_HIVE ' + #to_string(relationship) + ' 3 ' + second.choice_id + ' ' + #to_string(second.minerals));
		test.assert(f.failures == [] && second.minerals == (relationship == 8 ? 6 : 7) && second.choice_id == (relationship == 0 ? 'COLONY_POD' : 'SCOUT_PATROL'));
	});
}

const research = (vendetta) => {
	const f = test.natural_startup_fixture(16,16,'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY'],'Citizen');
	f.configure_declared_world();
	const definitions = #include('./_technology_rules_fixture').parse();
	for (row of [[0,'Biogenetics'],[2,'Information Networks'],[3,'Applied Physics'],[4,'Social Psych'],[32,'Planetary Networks']]) {
		const id = row[0]; definitions[id].name = row[1] + ''; definitions[id].prerequisites = [(0 - 1),(0 - 1)];
	}
	game.set('technology_rules',definitions);
	f.with_write(() => {
		game.technologies.replace(#include('../default/game/technology_rules').plan(definitions,[]));
		if (vendetta) { game.set_relationship(0,1,0,24); game.set_relationship(1,0,0,24); }
	});
	f.set_declared_research(2,[2],(0 - 1),0);
	const grant = game.technologies.choose_target(3,1);
	test.assert(grant == (vendetta ? 0 : 3));
	f.with_write(() => { game.grant_technology(2,grant,(0 - 1)); });
	const target = game.technologies.choose_target(3,1);
	test.assert(target == (vendetta ? 3 : 32));
	for (let year = 3; year <= (vendetta ? 12 : 7); year++) {
		f.set_declared_turn(year);
		const science = game.get_research_science(2).accumulated;
		const labs = #js_call('game/ai-controller','labIncome',{baseLabs:2,stored:science,rating:2,turn:year,faction:'UNIVERSITY'});
		const current = year == 3 ? target : game.get_research_state(2).target_id;
		f.with_write(() => { game.advance_research(2,year,current,labs,10); });
		const state = game.get_research_state(2);
		#print('W07_UNIV ' + #to_string(vendetta ? 24 : 0) + ' ' + #to_string(year) + ' ' + #to_string(state.target_id) +
			' ' + #to_string(game.get_research_science(2).accumulated));
		if (year == 7) {
			test.assert(game.technologies.has_tech(target,3) && game.get_research_science(2).accumulated == 0);
			test.assert(state.target_id == (vendetta ? 4 : 0));
		}
	}
	if (vendetta) {
		test.assert(game.technologies.has_tech(4,3) && game.get_research_state(2).target_id == 32 && game.get_research_science(2).accumulated == 0);
	}
};
behavior.scenario('University free advance and ordinary award choose from live ownership', () => { research(false); });
behavior.scenario('Alternate University research path completes Applied Physics then Social Psych', () => { research(true); });
behavior.scenario('First University Secrets award grants and rolls back both technology bits',() => {
	const f = test.natural_startup_fixture(16,16,'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY'],'Citizen'); f.configure_declared_world();
	const definitions = #include('./_technology_rules_fixture').parse();
	definitions[48].name = 'Secrets of the Human Brain'; definitions[48].prerequisites = [0,4];
	definitions[44].prerequisites = [(0 - 1),(0 - 1)]; definitions[1].name = 'Industrial Base'; definitions[1].prerequisites = [(0 - 1),(0 - 1)];
	game.set('technology_rules',definitions);
	f.with_write(() => { game.technologies.replace(#include('../default/game/technology_rules').plan(definitions,[])); });
	f.set_declared_research(2,[0,2,3,4,32],48,21); f.set_declared_turn(27);
	const event = #include('../default/game/event/advance_research');
	const e = {data:{player_id:2,turn_id:27,target_id:48,income:3,requirement:24}}; e.game = game;
	f.with_write(() => {
		const first = event.apply(e); e.applied = first;
		test.assert(game.technologies.has_tech(48,3) && game.technologies.has_tech(44,3) && game.get_research_state(2).target_id == 1);
		// A later grant to a different owner must survive this rollback.
		const extra = game.technologies.get(44); game.technologies.set(44,extra[0],extra[1]+2,extra[2]);
		event.rollback(e);
		test.assert(!game.technologies.has_tech(48,3) && !game.technologies.has_tech(44,3) && game.technologies.has_tech(44,1));
		test.assert(game.get_research_state(2).target_id == 48 && game.get_research_science(2).accumulated == 21);
		const brain = game.technologies.get(48); game.technologies.set(48,brain[0],2,brain[2]);
		event.apply(e);
		test.assert(game.technologies.has_tech(48,3) && !game.technologies.has_tech(44,3));
	}); f.retire();
});
#include('./_ai_economy_ledger')(behavior,test.economy_years);
