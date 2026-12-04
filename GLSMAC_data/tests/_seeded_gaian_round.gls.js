// The reference specifies the seven starting coordinates for seed 1. Supply
// those map inputs on flat arid terrain, then let normal planetfall, city
// production, research, treasury and computer orders run on the native world.
return (seed) => {
	test.assert(seed == 1,'Only the seed-1 starting sites have been recorded');
	const sites = [[19,67],[1,3],[12,8],[37,53],[32,20],[9,13],[14,60]];
	const f = test.natural_startup_fixture(40,80,'flat-arid');
	const game = f.game;
	#include('./_ai_opening_world')(f,true,sites);
	f.set_round_seed(seed);
	f.initialize_single_player('GAIANS','Citizen');
	game.get_settings().global.rules.set_blind_research(true);
	game.get_settings().global.map.type = 'mapfile';
	const failures = [];
	game.on('event_result',(e) => {
		if (!e.success) { failures :+ e.name + ''; }
	});
	f.start_world(true);
	const capital = game.tm.get_tile(sites[0][0],sites[0][1]).get_base();
	const session = game.get_opening_state().session;
	const opening = (action,base_id,previous,name) => {
		game.event('opening_command',{session:session,action:action,base_id:base_id,previous_name:previous,name:name});
		f.process_events();
	};
	opening('planetfall',0,'','');
	opening('name',capital.id,capital.name,'Gaia\'s Landing');
	f.opening_tick();
	opening('dismiss',0,'','');
	test.assert(game.get_opening_state().phase == 'map' && game.get_opening_state().automatic_end_turn,'Playable Gaian opening');
	f.enable_movement();

	// Each native allocator is process-wide. The first declared city and
	// vehicle correspond to original index zero in this new world.
	const starting_units = capital.get_tile().get_units();
	const scout = starting_units[0];
	f.scout = scout;
	const first_unit_id = scout.id + 0;
	const first_base_id = capital.id + 0;
	f.unit_runtime_id = (id) => { return id < 0 ? id : id - first_unit_id; };
	const projects = {COLONY_POD:0,FORMERS:1,SCOUT_PATROL:2};
	const designs = {ScoutPatrol:2,ScoutRover:320};
	const orders = {NO_ORDERS:0,HOLD:2};
	const filenames = {};
	for (source of #include('../default/factions').source_catalog()) { filenames[source.id] = source.block + ''; }
	f.world_snapshot = () => {
		test.assert(failures == [],'Rejected game events ' + #to_string(failures));
		const world = {map:{width:game.tm.get_map_width(),height:game.tm.get_map_height()},turn:game.get_turn(),players:[],bases:[],units:[]};
		const balances = {};
		for (p of game.get_players()) {
			const slot = p.id + 1;
			const faction = p.get_faction();
			const fields = faction.identity;
			const owned = [];
			const count = #sizeof(game.get('technology_rules'));
			for (let tech = 0; tech < count; tech++) { if (game.technologies.has_tech(tech,slot)) { owned :+ tech + 0; } }
			world.players :+ {id:slot,is_human:p.type == 'human',alive:p.is_alive(),faction_filename:filenames[faction.id],
				identity:{leader_name:fields[0],formal_name:fields[1],noun:fields[2],adjective:fields[3],leader_title:fields[4],leader_description:fields[5]},
				owned_tech_ids:owned,research_target:game.get_research_state(p.id).target_id,research_accumulated:game.get_research_science(p.id).accumulated};
			const key = #to_string(slot);
			balances[key] = p.get_energy_state().credits;
		}
		for (city of game.bm.get_bases()) {
			const tile = city.get_tile();
			const production = city.get_production();
			const project = projects[production.choice_id];
			test.assert(#is_defined(project),'Unmapped production choice ' + production.choice_id);
			const doctors = [];
			let workers = 0;
			for (pop of city.get_pops()) {
				const kind = pop.get_type();
				if (kind == 'WORKER') { workers++; }
				else { test.assert(kind == 'DOCTOR','Unmapped specialist ' + kind); doctors :+ 1; }
			}
			// This opening works only the base square. A new worked tile needs
			// its own measured mask bit before this observer can compare it.
			test.assert(city.get_worked_tiles() == [],'Unsupported worked tile outside the opening base square');
			world.bases :+ {runtime_id:city.id - first_base_id,owner:city.get_owner().id + 1,x:tile.x,y:tile.y,
				population:city.get_size(),workers:workers,specialists:#sizeof(doctors),doctor_codes:doctors,worked_mask:1,
				project_id:project,raw_minerals:production.minerals,raw_nutrients:city.get('accumulated_nutrients')};
		}
		for (unit of game.um.get_units()) {
			const tile = unit.get_tile();
			const definition = unit.get_def();
			const data = unit.get_editor_data();
			const order = unit.get_order();
			test.assert(#is_defined(designs[unit.def]) && #is_defined(orders[order]),'Unmapped vehicle or order');
			world.units :+ {runtime_id:f.unit_runtime_id(unit.id),owner:unit.owner + 1,x:tile.x,y:tile.y,
				prototype_name:definition.name,prototype_id:designs[unit.def],movement_spent:data.moves,order_code:orders[order],
				damage:data.damage,work:unit.get_terraforming().work_units};
		}
		return {world:world,energy_reserves:balances};
	};
	return f;
};
