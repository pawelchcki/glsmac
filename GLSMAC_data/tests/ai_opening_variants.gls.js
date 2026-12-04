const behavior = #include('./_behavior');
const emit = (route,id,world) => { #print('OPENING_VARIANT ' + route + ' ' + id + ' ' + #json_text_exact(world)); };
const ledger = (game,p) => {
	const owned = [];
	for (let tech = 0; tech < 89; tech++) { if (game.technologies.has_tech(tech,p.id + 1)) { owned :+ tech + 0; } }
	return {owned_tech_ids:owned,target_id:game.get_research_state(p.id).target_id,accumulated:game.get_research_science(p.id).accumulated};
};
const research = (flags) => {
	const f = test.natural_startup_fixture(40,80,'flat-arid'); const game = f.game;
	#include('./_ai_opening_world')(f,true);
	f.initialize_single_player('GAIANS','Citizen');
	game.get_settings().global.rules.set_blind_research(true);
	game.get_settings().global.map.type = 'mapfile';
	const route = 'research-' + #to_string(flags);
	const player = game.get_player(2);
	const events = []; const failures = [];
	game.on('event_result',(e) => {
		if (!e.success) { failures :+ e.name + ''; return; }
		if (e.name == 'initialize_technologies' || ((e.name == 'grant_technology' || e.name == 'advance_research') && e.data.player_id == player.id)) {
			events :+ ledger(game,player);
		}
	});
	f.start_world();
	const sample = (id) => {
		const rows = []; const cities = []; const units = [];
		for (owner of game.get_players()) { rows :+ ledger(game,owner); }
		for (city of game.bm.get_bases()) {
			const owner = city.get_owner(); const prod = city.get_production();
			let project = prod.choice_id + '';
			for (choice of owner.get_production_choices()) {
				if (choice.id == prod.choice_id && choice.name == 'Synthmetal Garrison') { project = 'SYNTHMETAL_SENTINELS'; }
				if (choice.id == prod.choice_id && choice.name == 'Scout Rover') { project = 'SCOUT_ROVER'; }
			}
			cities :+ [owner.id + 1,city.get_size(),project,prod.minerals + 0];
		}
		for (unit of game.um.get_units()) { units :+ [unit.owner + 1,unit.def + '']; }
		emit(route,id,{turn:game.get_turn(),research:rows,cities:cities,units:units,relations:[game.get_relationship(0,1),game.get_relationship(1,0)]});
	};
	const hold = () => {
		for (actor of game.um.get_units()) {
			if (actor.owner == 0 && actor.needs_orders()) { game.event('unit_hold',{unit_id:actor.id}); f.process_events(); }
		}
	};
	if (flags == 0) { sample('first-city'); }
	hold(); sample(flags == 0 ? 'held-year-2101' : 'held');
	if (flags > 0) {
		f.relationship_flags(0,1,flags,true); f.relationship_flags(1,0,flags,true); sample('prepared');
	}
	game.event('complete_turn',{}); f.process_events(); sample(flags == 0 ? 'year-2102' : 'resolved-2102');
	hold(); if (flags == 0) { sample('held-year-2102'); }
	game.event('complete_turn',{}); f.process_events(); sample(flags == 0 ? 'year-2103' : 'resolved-2103');
	emit(route,'events',events);
	test.assert(failures == [] && #sizeof(events) == 3 && game.get_turn() == 3,#to_string(failures));
	test.assert(events[0] == {owned_tech_ids:[2],target_id:(0 - 1),accumulated:0});
	const granted = flags == 24 ? [0,2] : [2,3];
	test.assert(events[1] == {owned_tech_ids:granted,target_id:(0 - 1),accumulated:0});
	test.assert(events[2] == {owned_tech_ids:granted,target_id:flags == 24 ? 3 : 32,accumulated:2});
	f.retire();
};
const cases = [];
for (word of [0,8,24]) {
	const flags = word + 0;
	cases :+ {name:'University opening research, Gaian-Hive relationship ' + #to_string(flags),run:() => { research(flags); }};
}
cases :+ {name:'Permanent elimination during Hive orders followed by a second rival round',
	run:() => { #include('./_ai_capture_elimination')(emit,ledger); }};
behavior.group_staged(cases);


// Use staged turns so the interpreter can collect temporaries between years.
if (#is_defined(test.relationship_years)) {
	test.economy_before_round = (f,year) => {
		if (year == 2) { f.relationship_flags(0,1,24,true); f.relationship_flags(1,0,24,true); }
		for (u of f.game.um.get_units()) {
			if (u.owner == 0 && u.needs_orders()) { f.game.event('unit_hold',{unit_id:u.id}); f.process_events(); }
		}
	};
	test.economy_after_round = (f,year) => {
		if (year >= 4) {
			const words = [];
			for (owner of f.game.get_players()) {
				for (let peer = (0-1); peer < 7; peer++) { words :+ f.relationship_flags(owner.id,peer,4294967295); }
			}
			emit('relationships',#to_string(year),words);
		}
	};
	#include('./_ai_economy_ledger')(behavior,test.relationship_years);
}
