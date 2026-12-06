// Inputs enter shipping base/turn handlers. The growth projection supplies the
// measured tile yields and keeps citizen choice, consumption and stores live.
const roster = ['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'];
const fixture = () => {
	const f = test.natural_startup_fixture(40,80,'flat-arid');
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(roster); f.configure_declared_world();
	return f;
};
const define = (game,id,fee,grants) => {
	game.bm.define_facility(id,{name:id,description:id,cost:40,cost_rows:4,maintenance:fee,grants:grants,
		render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1}});
};
const scout = (game,owner,tile) => {
	const data = {def:'ScoutPatrol',morale:1,health:1.0}; data.owner = owner; data.tile = tile;
	return game.um.spawn_unit(data);
};
const capture = (do_or_die) => {
	const f = fixture(); const game = f.game; const gaia = game.get_player(0); const hive = game.get_player(1); const university = game.get_player(2);
	const coords = [[19,67],[1,3],[12,8],[37,53],[32,20],[9,13],[14,60]];
	game.get_settings().global.rules.set_do_or_die(do_or_die);
	f.relationship_flags(1,2,2147516696,true); f.relationship_flags(2,1,2147516696,true);
	let target = null;
	f.with_write(() => {
		game.technologies.set(2,[(0 - 1),(0 - 1)],8,[0,0,0,0]);
		define(game,'NETWORK_NODE',1,['UNIVERSITY']);
		let i = 0;
		for (xy of coords) {
			const tile = game.tm.get_tile(xy[0],xy[1]); const owner = game.get_player(i); const site = game.bm.spawn_base(owner,tile,{name:'City ' + #to_string(i),facilities:['HEADQUARTERS']});
			site.create_pop({type:'DOCTOR'});
			let station = tile;
			if (i == 2) {
				target = site; site.create_pop({type:'DOCTOR'}); station = game.tm.get_tile(14,8);
				site.restore_production({choice_id:'',minerals:5,last_processed_turn:1},'');
			}
			if (i == 1) { station = game.tm.get_tile(11,7); }
			scout(game,owner,station);
			const credits = [11,9,10,110,10,10,10]; owner.change_energy(credits[i],0,1); i++;
		}
		game.advance_turn(2);
	});
	const counts = [0,0,0,0,0,0,0]; const inventory = {pods:0,formers:0,scouts:0}; let colocated = true; let anchor = null;
	for (id of f.audit_inspect().unit_ids) {
		const u = game.um.get_unit(id);
		counts[u.owner] = counts[u.owner] + 1;
		if (u.owner == 2) {
			if (u.def == 'ColonyPod') { inventory.pods = inventory.pods + 1; }
			if (u.def == 'Formers') { inventory.formers = inventory.formers + 1; }
			if (u.def == 'ScoutPatrol') { inventory.scouts = inventory.scouts + 1; }
			if (anchor == null) { anchor = u.get_tile(); } else if (u.get_tile() != anchor) { colocated = false; }
		}
	}
	const all_credits = []; const alive = [];
	for (player of game.get_players()) { all_credits :+ player.get_energy_state().credits; alive :+ player.is_alive(); }
	const prior = target.get_assimilation();
	const row = {owner:target.get_owner().id + 1, former_owner:prior.former_owner + 1, population:target.get_size(),
		minerals:target.get_production().minerals, turns:prior.turns + 0, city:[target.get_tile().x + 0,target.get_tile().y + 0],
		hq:target.has_facility('HEADQUARTERS'), node:target.has_facility('NETWORK_NODE'), alive:university.is_alive(),
		credits:[hive.get_energy_state().credits,university.get_energy_state().credits], counts:counts,
		inventory:inventory, all_credits:all_credits, all_alive:alive, colocated:colocated, faction_count:#sizeof(game.get_players()),
		relations:[f.relationship_flags(1,2,4294967295),f.relationship_flags(2,1,4294967295)],
		dormant_tech:game.technologies.has_tech(2,3)};
	f.retire(); return row;
};
const maintenance = (install) => {
	const f = fixture(); const game = f.game; const hive = game.get_player(1); const university = game.get_player(2);
	const energy = #include('../default/game/energy_income');
	const event = #include('../default/game/event/credit_energy_income');
	let result = null;
	f.with_write(() => {
		define(game,'NETWORK_NODE',1,['UNIVERSITY']); define(game,'PERIMETER_DEFENSE',0,['HIVE']); define(game,'RECREATION_COMMONS',1,[]);
		const buildings = ['HEADQUARTERS']; if (install) { buildings :+ 'RECREATION_COMMONS'; }
		const city = game.bm.spawn_base(hive,game.tm.get_tile(1,3),{facilities:buildings}); city.create_pop({type:'DOCTOR'});
		const lab = game.bm.spawn_base(university,game.tm.get_tile(12,8),{facilities:['HEADQUARTERS']}); lab.create_pop({type:'DOCTOR'});
		const first = energy.maintenance(game,1); f.set_declared_turn(2);
		const fee = energy.maintenance(game,1); const exempt = energy.maintenance(game,2);
		const income = energy.income(game,1); hive.change_energy(11 - income,0,2);
		if (!game.is_turn_complete(0)) { game.complete_turn(0); }
		const e = {caller:0,data:{turn_id:2,player_id:1,income:income,expected_balance:hive.get_energy_state().credits}}; e.game = game;
		const receipt = event.apply(e); const after = hive.get_energy_state().credits;
		e.applied = receipt; event.rollback(e);
		result = {opening:first,fee:fee,exempt:exempt,credits:after,undone:hive.get_energy_state().credits == 11 - income,
			grants:[city.has_facility('PERIMETER_DEFENSE'),lab.has_facility('NETWORK_NODE')]};
	});
	f.retire(); return result;
};
const growth = () => {
	const f = fixture(); const game = f.game; const owner = game.get_player(2); let city = null;
	const xy = [[12,8],[13,7],[14,8]];
	game.tm.on('get_tile_resources',(e) => {
		if (e.tile.x == 12 && e.tile.y == 8) { return {NUTRIENTS:2,MINERALS:3,ENERGY:2}; }
		return {NUTRIENTS:3,MINERALS:0,ENERGY:0};
	});
	f.with_write(() => {
		city = game.bm.spawn_base(owner,game.tm.get_tile(12,8),{facilities:['HEADQUARTERS']});
		const pop = city.create_pop({type:'WORKER'}); game.get('f_base_pop_work_tile')(city,pop,game.tm.get_tile(13,7));
		city.set('accumulated_nutrients',0);
	});
	const rows = [];
	for (let year = 1; year <= 9; year++) {
		if (year > 1) { f.set_declared_turn(year); game.event('process_base_growth',{base:city,turn_id:year + 0}); f.process_events(); }
		const intake = city.get_intake(); const costs = city.get_consumption();
		const worked = [[12,8]];
		for (pos of xy) { const tile = game.tm.get_tile(pos[0],pos[1]); if (city.is_tile_worked(tile)) { worked :+ [pos[0] + 0,pos[1] + 0]; } }
		rows :+ [city.get_size(),city.get('accumulated_nutrients'),intake.NUTRIENTS,costs.NUTRIENTS,intake.MINERALS,intake.ENERGY,worked];
	}
	f.retire(); return rows;
};
const completion = () => {
	const f = fixture(); const game = f.game; const owner = game.get_player(2);
	let city = null; let before = null; let after = null;
	f.set_declared_turn(13);
	f.with_write(() => {
		owner.add_production_choice('RECYCLING_TANKS',{type:'facility',id:'RECYCLING_TANKS'});
		for (rule of game.get('starting_unit_rules')) {
			if (rule.choice == 'COLONY_POD') { owner.add_production_choice(rule.choice,{type:'unit',id:rule.id,cost:rule.rows * 10,cost_rows:rule.rows,population_cost:rule.population}); }
		}
		city = game.bm.spawn_base(owner,game.tm.get_tile(12,8),{facilities:['HEADQUARTERS']});
		city.create_pop({type:'DOCTOR'});
		city.restore_production({choice_id:'RECYCLING_TANKS',minerals:35,last_processed_turn:13},'');
		before = city.get_intake();
		f.set_declared_turn(14);
		city.process_production(14,3); after = city.get_intake();
	});
	const r = {stock:city.get_production().minerals, project:city.get_production().choice_id, installed:city.has_facility('RECYCLING_TANKS'),
		delta:[after.NUTRIENTS-before.NUTRIENTS,after.MINERALS-before.MINERALS,after.ENERGY-before.ENERGY]};
	f.retire(); return r;
};
const selection = () => {
	const f = fixture(); const game = f.game; const owner = game.get_player(2);
	const policy = #include('../default/game/event/computer_base_production');
	const rows = []; let born = false;
	f.with_write(() => {
		owner.add_production_choice('RECYCLING_TANKS',{type:'facility',id:'RECYCLING_TANKS'});
		for (rule of game.get('starting_unit_rules')) {
			if (rule.choice == 'SCOUT_PATROL') { owner.add_production_choice(rule.choice,{type:'unit',id:rule.id,cost:rule.rows * 10,cost_rows:rule.rows,population_cost:0}); }
		}
		const city = game.bm.spawn_base(owner,game.tm.get_tile(12,8),{facilities:['HEADQUARTERS']});
		city.create_pop({type:'DOCTOR'});
		// The initial city and MY2112 bracket an independent Colony Pod trace.
		// Begin the continuous Scout -> facility -> Formers run at the latter.
		const sample = () => { const p = city.get_production(); rows :+ [p.choice_id + '',p.minerals + 0,city.has_facility('RECYCLING_TANKS')]; };
		city.restore_production({choice_id:'SCOUT_PATROL',minerals:5,last_processed_turn:1},''); sample();
		f.set_declared_turn(12); city.restore_production({choice_id:'SCOUT_PATROL',minerals:8,last_processed_turn:12},''); sample();
		game.set('technologies_initialized',true); game.set('technology_rules',[{id:1,token:'Ecology'}]);
		game.technologies.set(1,[(0 - 1),(0 - 1)],0,[0,0,0,0]);
		for (let turn = 13; turn <= 17; turn++) {
			f.set_declared_turn(turn); const receipt = city.process_production(turn,3);
			if (#is_defined(receipt.unit_receipt)) {
				for (unit of city.get_tile().get_units()) { if (unit.def == 'ScoutPatrol' && unit.get_home_base_id() == city.id) { born = true; } }
			}
			if (turn == 17) { game.technologies.set(1,[(0 - 1),(0 - 1)],8,[0,0,0,0]); }
			const event = {caller:0,data:{turn_id:turn + 0,player_id:2}}; event.game = game; policy.apply(event);
			if (turn != 15) { sample(); }
		}
	}); f.retire();
	return {rows:rows,born:born};
};
return {fixture:fixture,define:define,capture:capture,maintenance:maintenance,growth:growth,completion:completion,selection:selection};
