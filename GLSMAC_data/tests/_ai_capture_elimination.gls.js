// Fixed coordinates and the bilateral declaration are fixture inputs. The two
// following rounds run the ordinary AI movement, capture and upkeep handlers.
return (emit,ledger) => {
	const f = test.natural_startup_fixture(40,80,'flat-arid'); const game = f.game;
	#include('./_ai_opening_world')(f,true);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'],'Citizen');
	const rules = game.get_settings().global.rules;
	const before = rules.get_do_or_die(); rules.set_do_or_die(true); rules.set_blind_research(true);
	f.configure_declared_world();
	const actors = []; const sites = []; const failures = [];
	const coords = [[19,67],[1,3],[12,8],[37,53],[32,20],[9,13],[14,60]];
	game.on('event_result',(e) => { if (!e.success) { failures :+ e.name + ''; } });
	game.event('initialize_technologies',{rows:#include('../default/game/technology_rules').plan(game.get('technology_rules'),game.get_players())});
	f.process_events();
	f.with_write(() => {
		for (p of game.get_players()) {
			const xy = coords[p.id]; const tile = game.tm.get_tile(xy[0],xy[1]);
			for (rule of game.get('starting_unit_rules')) {
				if (rule.prerequisite == 'None' || p.id == 0) {
					p.add_production_choice(rule.choice,{type:'unit',id:rule.id,cost:rule.rows * 10,cost_rows:rule.rows,population_cost:rule.population});
				}
			}
			const site = game.bm.spawn_base(p,tile,{facilities:['HEADQUARTERS']});
			site.create_pop({type:'DOCTOR'}); site.set('accumulated_nutrients',0);
			site.restore_production({choice_id:p.id == 0 ? 'FORMERS' : 'SCOUT_PATROL',minerals:p.id == 0 ? 9 : 5,last_processed_turn:1},'');
			sites :+ site;
			const actor = game.um.spawn_unit({def:p.id == 4 ? 'ScoutRover' : 'ScoutPatrol',owner:p,tile:tile,health:1.0,morale:1});
			actors :+ actor.id + 0;
			const initial = 10 + p.get_faction().economy_bonuses.starting_energy + (p.id == 0 ? 1 : 0);
			p.change_energy(initial - p.get_energy_state().credits,p.get_energy_state().credits,1);
		}
	});
	game.event('unit_hold',{unit_id:actors[0]}); f.process_events();
	const target = sites[2];
	const snapshot = () => {
		const units = []; const owners = []; const cities = []; const credits = []; const research = [];
		for (unit of game.um.get_units()) { units :+ [unit.owner + 1,unit.def + '',unit.get_tile().x + 0,unit.get_tile().y + 0]; }
		for (p of game.get_players()) { owners :+ p.is_alive(); credits :+ p.get_energy_state().credits; research :+ ledger(game,p); }
		for (city of game.bm.get_bases()) { cities :+ [city.get_owner().id + 1,city.get_tile().x + 0,city.get_tile().y + 0,city.get_size()]; }
		const rel = []; for (from of game.get_players()) { for (let to = (0 - 1); to < 7; to++) { rel :+ f.relationship_flags(from.id,to,4294967295); } }
		const assimilation = target.get_assimilation();
		return {cities:cities,alive:owners,units:units,credits:credits,relations:rel,research:research,
			former:assimilation.former_owner + 1,assimilation:assimilation.turns + 0,
			network:target.has_facility('NETWORK_NODE'),hq:target.has_facility('HEADQUARTERS'),minerals:target.get_production().minerals,
			dormant:game.technologies.has_tech(2,3)};
	};
	emit('capture','rule',[before,rules.get_do_or_die()]);
	emit('capture','held',snapshot());
	f.place_diplomatic_unit(actors[1],11,7); f.place_diplomatic_unit(actors[2],14,8);
	f.relationship_flags(1,2,24,true); f.relationship_flags(2,1,24,true);
	f.with_write(() => { target.create_pop({type:'DOCTOR'}); });
	emit('capture','prepared',snapshot());
	const phases = [];
	const notice = #include('../default/ui/parts/game/popup/planet_notice');
	const header = {}; const body = {text:(props) => { return props; },button:(props) => { return {on:(event,fn) => {}}; }};
	const window = {listen:(source,event,handler) => { source.on(event,handler); }};
	const p = {create:(title,w,h,make) => { make(body,(accepted) => {}); const d = {}; d.el = window; d.header_text = header; return d; }};
	p.game = game; notice.init(p);
	notice.attach(p,{show:(id) => {
		test.assert(game.get_active_faction_slot() == 2 && target.get_owner().id == 1 && !game.get_player(2).is_alive());
		test.assert(!game.um.has_unit(actors[2]) && game.um.get_unit(actors[1]).movement == 0.0);
		test.assert(id == 'planet_notice'); emit('capture','notice',[notice.header.text,notice.message.text,notice.detail.text]);
		emit('capture','university-eliminated',snapshot());
	}});
	game.on('enemy_turn',(e) => {
		phases :+ [e.turn + 0,e.slot + 0,#sizeof(game.um.get_units())];
		if (e.slot == 2 && e.turn == 1) { emit('capture','pre-transfer',snapshot()); }
	});
	game.on('faction_upkeep',(e) => {
		if (e.slot == 4 && e.turn == 1) { emit('capture','capture-return',snapshot()); }
	});
	for (let year = 2; year <= 3; year++) {
		game.event('complete_turn',{}); f.process_events(); emit('capture','year-' + #to_string(2100 + year),snapshot());
	}
	test.assert(phases[0] == [1,2,7] && phases[1] == [1,4,6] && #sizeof(phases) == 12);
	emit('capture','phases',phases);
	test.assert(failures == [] && !game.get_player(2).is_alive() && game.get_turn() == 3,#to_string(failures));
	f.retire();
};
