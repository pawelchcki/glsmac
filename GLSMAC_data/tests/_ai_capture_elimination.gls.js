// Fixed coordinates and the bilateral declaration are fixture inputs. The two
// following rounds run the ordinary AI movement, capture and upkeep handlers.
return (emit,ledger) => {
	const f = test.natural_startup_fixture(40,80,'flat-arid'); const game = f.game;
	const coords = [[19,67],[1,3],[12,8],[37,53],[32,20],[9,13],[14,60]];
	#include('./_ai_opening_world')(f,true,coords);
	f.initialize_single_player('GAIANS','Citizen');
	const rules = game.get_settings().global.rules;
	const before = rules.get_do_or_die(); rules.set_do_or_die(true); rules.set_blind_research(true);
	game.get_settings().global.map.type = 'mapfile';
	const failures = [];
	game.on('event_result',(e) => { if (!e.success) { failures :+ e.name + ''; } });
	f.start_world();
	const actors = []; const sites = game.bm.get_bases();
	for (unit of game.um.get_units()) { actors :+ unit.id + 0; }
	game.event('unit_hold',{unit_id:actors[0]}); f.process_events();
	const target = sites[2];
	const snapshot = () => {
		const units = []; const owners = []; const cities = []; const nodes = []; const credits = []; const research = [];
		for (unit of game.um.get_units()) { units :+ [unit.owner + 1,unit.def + '',unit.get_tile().x + 0,unit.get_tile().y + 0]; }
		for (p of game.get_players()) { owners :+ p.is_alive(); credits :+ p.get_energy_state().credits; research :+ ledger(game,p); }
		for (city of game.bm.get_bases()) {
			cities :+ [city.get_owner().id + 1,city.get_tile().x + 0,city.get_tile().y + 0,city.get_size()];
			nodes :+ city.has_facility('NETWORK_NODE');
		}
		const rel = []; for (from of game.get_players()) { for (let to = (0 - 1); to < 7; to++) { rel :+ f.relationship_flags(from.id,to,4294967295); } }
		let workers = 0;
		for (pop of target.get_pops()) { if (pop.get_type() == 'WORKER') { workers++; } }
		const assimilation = target.get_assimilation();
		return {workers:workers,cities:cities,nodes:nodes,alive:owners,units:units,credits:credits,relations:rel,research:research,
			former:assimilation.former_owner + 1,assimilation:assimilation.turns + 0,
			network:target.has_facility('NETWORK_NODE'),hq:target.has_facility('HEADQUARTERS'),minerals:target.get_production().minerals,
			dormant:game.technologies.has_tech(2,3)};
	};
	emit('capture','rule',[before,rules.get_do_or_die()]);
	emit('capture','held',snapshot());
	f.place_diplomatic_unit(actors[1],11,7); f.place_diplomatic_unit(actors[2],14,8);
	f.relationship_flags(1,2,24,true); f.relationship_flags(2,1,24,true);
	f.with_write(() => {
		target.create_pop({type:'WORKER'});
		const origin = game.um.get_unit(actors[1]).get_tile(); const center = target.get_tile();
		const known = game.get_known_tiles(1,false);
		const observed = #clone(known);
		for (tile of [origin,center]) {
			const index = tile.y * (game.tm.get_map_width() / 2) + tile.x / 2;
			let already_known = false;
			for (prior of known) { if (index == prior) { already_known = true; break; } }
			if (!already_known) { observed :+ index + 0; }
		}
		game.replace_shared_tiles(1,known,observed);
	});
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
	});
	game.on('base_capture_entry',(e) => {
		emit('capture','capture-entry',snapshot());
	});
	// The notice listener was registered first. The transfer publishes this
	// notification before dispatching the next living faction's budget.
	game.on('faction_eradicated',(e) => { emit('capture','capture-return',snapshot()); });

	for (let year = 2; year <= 3; year++) {
		game.event('complete_turn',{}); f.process_events(); emit('capture','year-' + #to_string(2100 + year),snapshot());
	}
	test.assert(phases[0] == [1,2,7] && phases[1] == [1,4,6] && #sizeof(phases) == 12);
	emit('capture','phases',phases);
	test.assert(failures == [] && !game.get_player(2).is_alive() && game.get_turn() == 3,#to_string(failures));
	f.retire();
};
