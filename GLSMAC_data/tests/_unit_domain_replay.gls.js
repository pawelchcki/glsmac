// Inputs are reconstructed from the clean scenario and its prepared checkpoint.
// Each projection below observes the native world after a shipped command.
const world = (naval) => {
	const f = test.natural_startup_fixture(40,80,'flat-arid');
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS',naval == true ? 'PIRATES' : 'PEACEKEEPERS'],'Citizen');
	f.configure_declared_world();
	return f;
};
const define = (game,id,domain,moves) => {
	game.um.define_unit(id,{name:id,morale:'STANDARD',type:'static',movement_type:domain,movement_per_turn:moves,
		render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
};
const air = (row) => {
	const f = world(); const game = f.game; const tm = game.get_tm(); const route = []; const evaluations = [];
	const id = row.jet ? 'WORKSHOP_128/5/0/0/1/-1/-1' : 'UnityScoutChopper';
	let plane = null;
	f.with_write(() => {
		define(game,id,'air',row.jet ? 10 : 8);
		for (city of row.bases) { game.bm.spawn_base(game.get_player(city[0]),tm.get_tile(city[1],city[2]),{facilities:['HEADQUARTERS']}); }
		for (actor of row.units) {
			const u = game.um.spawn_unit({def:actor[0] ? id : 'ScoutPatrol',owner:game.get_player(actor[1]),
				tile:tm.get_tile(actor[2],actor[3]),health:1.0 - #to_float(actor[4]) / 10.0,morale:1});
			if (actor[0]) { plane = u; }
		}
	});
	game.on('ai_unit_action',(e) => {
		if (e.unit_id == plane.id) {
			if (e.action == 'move') { route :+ [e.x + 0,e.y + 0]; }
			if (e.action == 'evaluate') { evaluations :+ [e.x + 0,e.y + 0]; }
		}
	});
	f.with_write(() => { game.advance_turn(2); });
	return {path:route,targets:evaluations,spent:3 * #round(plane.get_def().movement_per_turn - plane.movement)};
};
const climate = (row) => {
	const f = world(); f.enable_movement(); const game = f.game; const tm = game.get_tm();
	const center = tm.get_tile(19,67); const shelf = tm.get_tile(21,67); const owner = game.get_player(0);
	let scout = null; let ship = null; const ship_def = 'WORKSHOP_68/3/19/1/1/-1/-1';
	f.with_write(() => {
		tm.apply_terrain([{x:21,y:67,canonical:{elevation:(0 - 20),is_water:true}}],[]);
		define(game,ship_def,'water',3);
		game.bm.spawn_base(owner,center,{facilities:['HEADQUARTERS']});
		scout = game.um.spawn_unit({def:'ScoutPatrol',owner:owner,tile:shelf,health:1.0,morale:1});
		ship = game.um.spawn_unit({def:ship_def,owner:owner,tile:shelf,health:1.0,morale:1});
		const e = {caller:0,data:{unit_id:scout.id + 0}}; e.game = game;
		#include('../default/game/event/unit_sentry').apply(e);
		ship.set_order('HOLD');
	});
	const slot = ship.vehicle_slot + 0; const id = ship.id + 0;
	f.with_write(() => { tm.schedule_climate((0 - 1),row.progress,1,20,0); game.advance_turn(2); });
	const move = #include('../default/game/event/move_unit');
	const e = {caller:0,data:{}}; e.game = game; e.data.unit = game.um.get_unit(scout.id); e.data.tile = center;
	if (row.west && !#is_defined(move.validate(e))) {
		e.resolved = move.resolve(e); f.with_write(() => { move.apply(e); }); f.finish_unit_move(scout.id);
	}
	const actor = game.um.get_unit(scout.id);
	return {ship:game.um.has_unit(id),boarded:actor.boarded,link:actor.carrier == slot,
		tile:[actor.get_tile().x + 0,actor.get_tile().y + 0],water:shelf.is_water,sea:tm.get_climate().sea_level};
};
const naval = (row) => {
	const f = world(true); const game = f.game; const tm = game.get_tm(); const owner = game.get_player(6);
	#include('../default/game/domain_upkeep').configure(game);
	const transport = 'WORKSHOP_3/3/19/0/1/-1/-1';
	let ship = null; let scout = null; let pod = null; let worker = null;
	const at = (point) => { return tm.get_tile(point[0],point[1]); };
	const capital = at([2,76]); const port = at([37,75]); const work_tile = at([2,78]);
	f.with_write(() => {
		const patches = [];
		// Local synthetic shelf with the recorded sea lane and landing square.
		for (let y = 69; y < 80; y++) {
			for (let x = y % 2; x < 40; x += 2) {
				if ((x < 9 || x > 32) && (x != 3 || y != 73)) {
					patches :+ {x:x + 0,y:y + 0,canonical:{elevation:(0 - 480),is_water:true}};
				}
			}
		}
		tm.apply_terrain(patches,[]);
		game.bm.spawn_base(owner,capital,{facilities:['HEADQUARTERS']});
		if (row.mode == 'transport') {
			game.bm.spawn_base(owner,port,{facilities:[]});
			define(game,transport,'water',3);
			const start = at(row.start);
			scout = game.um.spawn_unit({def:'ScoutPatrol',owner:owner,tile:row.boarded ? start : capital,health:1.0,morale:1});
			ship = game.um.spawn_unit({def:transport,owner:owner,tile:start,health:1.0,morale:1});
			if (row.boarded) { scout.set_order('SENTRY'); scout.board_transport(); } else { scout.set_order('HOLD'); }
		}
		if (row.mode == 'found') {
			define(game,'SeaEscapePod','water',4);
			pod = game.um.spawn_unit({def:'SeaEscapePod',owner:owner,tile:capital,health:1.0,morale:1});
		}
		if (row.mode == 'former') {
			const id = 'WORKSHOP_448/3/18/0/1/-1/-1';
			game.um.define_unit(id,{name:'Sea Formers',morale:'STANDARD',type:'static',movement_type:'water',movement_per_turn:4,
				can_terraform:true,combat:{kind:'civilian',offense:0,defense:1,reactor:1},
				render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
			worker = game.um.spawn_unit({def:id,owner:owner,tile:capital,health:1.0,morale:1});
		}
	});
	const id = pod == null ? 0 : pod.id + 0;
	const positions = []; const work = [];
	game.on('ai_unit_action',(e) => { if (e.action == 'move') { positions :+ [e.x + 0,e.y + 0]; } });
	for (let turn = 2; turn <= row.turns + 1; turn++) {
		f.with_write(() => { game.advance_turn(turn); }); f.process_events();
		if (worker != null) { work :+ (worker.get_terraforming().work_units + 0); }
	}
	if (row.mode == 'found') { return {path:positions,consumed: !game.um.has_unit(id),founded:port.get_base() != null}; }
	if (row.mode == 'former') {
		const kelp = work_tile.terraforming.farm;
		for (let turn = 6; turn <= 10; turn++) { f.with_write(() => { game.advance_turn(turn); }); f.process_events(); }
		test.assert(work_tile.terraforming.farm && work_tile.terraforming.solar,'Pirate Sea Former retains Kelp and completes a Tidal Harness');
		return {path:positions,work:work,kelp:kelp};
	}
	return {ship:[ship.get_tile().x + 0,ship.get_tile().y + 0],scout:[scout.get_tile().x + 0,scout.get_tile().y + 0],
		boarded:game.um.get_unit(scout.id).boarded,count:game.um.get_unit(ship.id).cargo_count};
};
const field = (row) => {
	const f = world(); f.enable_movement(); const game = f.game; const tm = game.get_tm();
	const owner = game.get_player(0); const peer = game.get_player(1);
	const at = (point) => { return tm.get_tile(point[0],point[1]); };
	const city = at([19,67]); let unit = null; let target = null;
	const id = 'WORKSHOP_64/0/0/0/1/' + #to_string(row.ability) + '/-1';
	f.with_write(() => {
		game.bm.spawn_base(owner,city,{facilities:['HEADQUARTERS']});
		define(game,id,'land',1);
		if (row.mode == 'probe') {
			if (!game.um.has_unit_definition('ProbeTeam')) { define(game,'ProbeTeam','land',2); }
			unit = game.um.spawn_unit({def:'ProbeTeam',owner:owner,tile:at([21,67]),health:1.0,morale:1});
			target = game.um.spawn_unit({def:id,owner:peer,tile:at([22,68]),health:1.0,morale:1});
			owner.change_energy(500 - owner.get_energy_state().credits,owner.get_energy_state().credits,1);
		} else { unit = game.um.spawn_unit({def:id,owner:owner,tile:city,health:1.0,morale:1}); }
	});
	if (row.mode == 'probe') {
		const cost = target.field_subversion_cost + 0;
		const handler = #include('../default/game/event/probe_subvert');
		const e = {caller:0,data:{unit_id:unit.id + 0,target:target.id + 0,owner:1,cost:cost,turn:1}}; e.game = game;
		test.assert(!#is_defined(handler.validate(e)),'Funded field capture');
		f.with_write(() => { e.applied = handler.apply(e); });
		const captured = game.um.get_unit(target.id);
		const result = {cost:cost,credits:owner.get_energy_state().credits,owner:captured.owner + 1,
			home:captured.get_production_home() == city.get_base().id,stack:unit.get_tile() == target.get_tile()};
		f.with_write(() => { handler.rollback(e); });
		test.assert(game.um.get_unit(target.id).owner == 1 && owner.get_energy_state().credits == 500 && unit.get_tile() == at([21,67]));
		return result;
	}
	const move = (to) => {
		const handler = #include('../default/game/event/move_unit');
		const e = {caller:0,data:{}}; e.game = game; e.data.unit = unit; e.data.tile = at(to);
		test.assert(!#is_defined(handler.validate(e))); e.resolved = handler.resolve(e);
		f.with_write(() => { handler.apply(e); }); f.finish_unit_move(unit.id);
	};
	if (row.mode == 'radar') {
		const known = () => {
			const seen = [];
			for (let y = 62; y < 75; y++) {
				for (let x = 14 + y % 2; x < 26; x += 2) {
					if ((game.diplomacy.tile_mask(x,y) / 2) % 2 == 1) { seen :+ [x + 0,y + 0]; }
				}
			}
			return seen;
		};
		const before = known(); move(row.destination); return {before:before,after:known()};
	}
	const states = []; const state = () => {
		states :+ [unit.get_tile().x + 0,unit.get_tile().y + 0,#round((1.0 - unit.health) * 10.0),3 * #round(1.0 - unit.movement)];
	};
	const drop = #include('../default/game/event/unit_airdrop');
	for (point of row.targets) {
		const e = {caller:0,data:{unit_id:unit.id + 0,turn:1,from_x:unit.get_tile().x + 0,from_y:unit.get_tile().y + 0,x:point[0],y:point[1]}}; e.game = game;
		if (!#is_defined(drop.validate(e))) { f.with_write(() => { drop.apply(e); }); f.finish_unit_move(unit.id); }
		state();
	}
	move(row.ground); state();
	return {states:states};
};
const movement = (row) => {
	const f = world(); f.enable_movement(); const game = f.game; const tm = game.get_tm();
	const at = (point) => { return tm.get_tile(point[0],point[1]); };
	const owner = game.get_player(0); const peer = game.get_player(1);
	const id = 'WORKSHOP_64/0/0/0/1/' + #to_string(row.ability) + '/-1';
	let actor = null; let ship = null; let defender = null;
	const cargo = row.mode == 'repair' || row.mode == 'assault';
	const origin = at(row.route[0]);
	f.with_write(() => {
		game.bm.spawn_base(owner,at([19,67]),{facilities:['HEADQUARTERS']});
		const stats = #js_call('game/workshop-components','statistics',{chassis:0,weapon:0,armor:0,reactor:1,ability1:row.ability,ability2:(0 - 1)});
		define(game,id,'land',stats.movement);
		if (cargo) {
			const changes = [];
			for (let i = 1; i < #sizeof(row.route); i++) {
				const p = row.route[i]; changes :+ {x:p[0],y:p[1],canonical:{elevation:(0 - 480),is_water:true}};
			}
			tm.apply_terrain(changes,[]);
			const foil = 'WORKSHOP_68/3/19/0/1/' + #to_string(row.bay ? 21 : (0 - 1)) + '/-1';
			define(game,foil,'water',3); ship = game.um.spawn_unit({def:foil,owner:owner,tile:origin,health:1.0,morale:1});
		}
		actor = game.um.spawn_unit({def:id,owner:owner,tile:origin,health:row.mode == 'repair' ? 0.4 : 1.0,morale:1});
		if (cargo) { actor.set_order('SENTRY'); actor.board_transport(); }
		if (row.mode == 'cloak' || row.mode == 'assault') {
			game.set_relationship(0,1,game.get_relationship(0,1),24);
			defender = game.um.spawn_unit({def:'ScoutPatrol',owner:peer,tile:at(row.enemy),health:1.0,morale:1});
		}
	});
	const states = []; const unit = cargo ? ship : actor;
	for (let i = 1; i < #sizeof(row.route); i++) {
		const destination = at(row.route[i]);
		const e = {caller:0,data:{}}; e.game = game; e.data.unit = unit; e.data.tile = destination;
		const move = #include('../default/game/event/move_unit');
		if (!#is_defined(move.validate(e))) { e.resolved = move.resolve(e); f.with_write(() => { move.apply(e); }); f.finish_unit_move(unit.id); }
		states :+ [actor.get_tile().x + 0,actor.get_tile().y + 0,3 * #round(unit.get_def().movement_per_turn - unit.movement)];
	}
	if (row.mode == 'assault') {
		const e = {caller:0,data:{unit_id:ship.id + 0}}; e.game = game;
		f.with_write(() => { #include('../default/game/event/unit_unload').apply(e); });
		const attack = {caller:0,data:{}}; attack.game = game; attack.data.attacker = actor; attack.data.defender = defender;
		return {accepted: !#is_defined(#include('../default/game/event/attack_unit').validate(attack))};
	}
	if (row.mode == 'repair') {
		f.with_write(() => { game.advance_turn(2); });
		const live = game.um.get_unit(actor.id);
		return {states:states,damage:#round((1.0 - live.health) * 10.0),boarded:live.boarded,link:live.carrier == ship.vehicle_slot};
	}
	return {states:states};
};
const production = (row) => {
	const pirate = row.mode == 'pirate'; const f = world(pirate);
	const game = f.game; const tm = game.get_tm(); const owner = game.get_player(pirate ? 6 : 0);
	const city = tm.get_tile(row.city[0],row.city[1]); const service = #include('../default/game/workshop');
	let scout = null; let base = null; let old = null;
	const catalog = service.policy(game,'initialize',{faction:owner.id + 1,technologies:pirate ? ['DocFlex','Ecology'] : ['DocFlex','Indust']});
	const project = pirate ? 'WORKSHOP_3' : 'WORKSHOP_68';
	if (!pirate) { game.get_settings().global.map.preset_level = 0; }
	const recipe = pirate ? service.find(catalog,3) : {slot:68,name:'Transport',chassis:3,weapon:19,armor:1,reactor:1,ability1:(0 - 1),ability2:(0 - 1),rows:4,prototyped:true,obsolete:false};
	if (!pirate) { catalog.designs :+ recipe; }
	const definition = project + '/3/19/' + #to_string(recipe.armor) + '/1/-1/-1';
	f.with_write(() => {
		// Both projections start at the prepared MY2103 production boundary.
		game.advance_turn(2); game.advance_turn(3);
		const sea = pirate ? city : tm.get_tile(20,66);
		tm.apply_terrain([{x:sea.x,y:sea.y,canonical:{is_water:true,elevation:(0 - 240)}}],[]);
		base = game.bm.spawn_base(owner,city,{facilities:['HEADQUARTERS']});
		const pop = base.create_pop({type:'DOCTOR'});
		if (pirate) {
			// Supply the two worked minerals alongside the capital square's one.
			const worked = tm.get_tile(city.x + 1,city.y + 1);
			const improvements = tm.get_terrain_state(worked.x,worked.y).terraforming;
			improvements.forest = true;
			tm.apply_terrain([{x:worked.x,y:worked.y,terraforming:improvements}],[]);
			game.get('f_base_pop_work_tile')(base,pop,worked);
		}
		service.sync(game,owner,null,catalog);
		if (pirate) { owner.add_production_choice('SCOUT_PATROL',{type:'unit',id:'ScoutPatrol',cost:10,cost_rows:1,population_cost:0}); }
		scout = game.um.spawn_unit({def:'ScoutPatrol',owner:owner,tile:city,health:1.0,morale:1});
		if (!pirate) {
			old = game.um.spawn_unit({def:definition,owner:owner,tile:city,health:1.0,morale:1});
			scout.set_order('SENTRY'); scout.board_transport();
			game.um.despawn_unit(old.id);
		}
		base.restore_production({choice_id:pirate ? 'SCOUT_PATROL' : project,minerals:pirate ? row.before : row.stock,last_processed_turn:game.get_turn()},'');
	});
	game.set('technology_rules',[]); game.set('technologies_initialized',true);
	let selection = ''; const slot = game.um.get_unit(scout.id).carrier + 0;
	f.with_write(() => {
		if (pirate) {
			const e = {caller:0,data:{turn_id:game.get_turn(),player_id:owner.id}}; e.game = game;
			#include('../default/game/event/computer_base_production').apply(e);
			selection = base.get_production().choice_id + '';
			const prepared = base.get_production();
			test.assert(prepared.minerals == row.before,'Foil stock before the declared mineral input');
			prepared.minerals = row.stock; base.restore_production(prepared,'');
		}
		game.advance_turn(4);
	});
	let ship = null; for (unit of city.get_units()) { if (unit.def == definition) { ship = unit; } }
	if (pirate) {
		test.assert(ship != null,'Pirate Foil was produced');
		const next = base.get_production().choice_id;
		return {choice:selection,minerals:base.get_production().minerals,next:next,
			tile:[ship.get_tile().x + 0,ship.get_tile().y + 0],home:ship.get_production_home() == base.id,
			spent:3 * #round(ship.get_def().movement_per_turn - ship.movement)};
	}
	const held = game.um.get_unit(scout.id).boarded;
	const empty = ship == null || ship.cargo_count == 0;
	if (ship != null) {
		const e = {caller:0,data:{unit_id:scout.id + 0}}; e.game = game;
		f.with_write(() => { #include('../default/game/event/unit_sentry').apply(e); });
	}
	const passenger = game.um.get_unit(scout.id);
	return {ship:ship != null,minerals:base.get_production().minerals,empty:empty,previouslyBoarded:held,
		boarded:passenger.boarded,retained:passenger.carrier == slot,reused:ship != null && ship.vehicle_slot == slot};
};
const support = (row) => {
	const f = world(); const game = f.game; const owner = game.get_player(0); const tile = game.tm.get_tile(19,67);
	const clean = 'WORKSHOP_64/0/0/0/1/16/-1';
	let city = null;
	f.with_write(() => {
		city = game.bm.spawn_base(owner,tile,{facilities:['HEADQUARTERS']}); city.create_pop({type:'DOCTOR'});
		define(game,clean,'land',1); game.um.spawn_unit({def:'ScoutPatrol',owner:owner,tile:tile,health:1.0,morale:1});
		owner.add_production_choice('SCOUT_PATROL',{type:'unit',id:'ScoutPatrol',cost:10,cost_rows:1,population_cost:0});
		owner.add_production_choice('WORKSHOP_64',{type:'unit',id:clean,cost:10,cost_rows:1,population_cost:0});
		for (let n = 0; n < 3; n++) {
			const project = n == 2 && row.clean ? 'WORKSHOP_64' : 'SCOUT_PATROL';
			city.restore_production({choice_id:project,minerals:10,last_processed_turn:n + 1},'');
			game.advance_turn(n + 2);
		}
	});
	return {roster:#sizeof(game.um.supported_units(city.id)),cost:city.get_consumption().MINERALS};
};
const disembark = (row) => {
	const f = world(); const game = f.game; f.enable_movement(); const tm = game.get_tm();
	const port = tm.get_tile(19,67); const shelf = tm.get_tile(21,67); const owner = game.get_player(0);
	const id = 'WORKSHOP_68/3/19/1/1/-1/-1'; let scout = null; let ship = null;
	f.with_write(() => {
		tm.apply_terrain([{x:21,y:67,canonical:{elevation:(0 - 480),is_water:true}}],[]);
		game.bm.spawn_base(owner,port,{facilities:['HEADQUARTERS']});
		define(game,id,'water',3); scout = game.um.spawn_unit({def:'ScoutPatrol',owner:owner,tile:port,health:1.0,morale:1});
		ship = game.um.spawn_unit({def:id,owner:owner,tile:port,health:1.0,morale:1});
	});
	const read = () => {
		const u = game.um.get_unit(scout.id);
		return [u.get_tile().x + 0,u.get_tile().y + 0,ship.get_tile().x + 0,ship.get_tile().y + 0,
			3 * #round(3.0 - ship.movement),3 * #round(1.0 - u.movement),u.boarded,u.carrier == ship.vehicle_slot];
	};
	const move = (actor,destination) => {
		const e = {caller:0,data:{}}; e.game = game; e.data.unit = game.um.get_unit(actor.id); e.data.tile = destination;
		const handler = #include('../default/game/event/move_unit');
		test.assert(!#is_defined(handler.validate(e))); e.resolved = handler.resolve(e);
		f.with_write(() => { handler.apply(e); }); f.finish_unit_move(actor.id);
	};
	const states = [read()]; const e = {caller:0,data:{unit_id:scout.id + 0}}; e.game = game;
	f.with_write(() => { #include('../default/game/event/unit_sentry').apply(e); }); states :+ read();
	move(ship,shelf); states :+ read(); e.data.unit_id = ship.id + 0;
	f.with_write(() => { #include('../default/game/event/unit_unload').apply(e); }); states :+ read();
	move(scout,port); states :+ read();
	return {states:states};
};
const spotting = (row) => {
	const f = world(); const game = f.game; f.enable_movement(); const tm = game.get_tm();
	const at = (point) => { return tm.get_tile(point[0],point[1]); };
	const id = 'WORKSHOP_127/3/19/0/1/' + #to_string(row.ability) + '/-1';
	let target = null; let actor = null;
	f.with_write(() => {
		const patches = [];
		for (key of ['water','approach','target']) { const tile = row[key]; patches :+ {x:tile[0],y:tile[1],canonical:{elevation:(0 - 480),is_water:true}}; }
		tm.apply_terrain(patches,[]);
		game.bm.spawn_base(game.get_player(0),at(row.home),{facilities:['HEADQUARTERS']});
		define(game,id,'water',3); define(game,'WORKSHOP_64/3/0/0/1/-1/-1','water',4);
		actor = game.um.spawn_unit({def:'WORKSHOP_64/3/0/0/1/-1/-1',owner:game.get_player(0),tile:at(row.home),health:1.0,morale:1});
		target = game.um.spawn_unit({def:id,owner:game.get_player(1),tile:at(row.target),health:1.0,morale:1});
	});
	const masks = [];
	for (key of ['water','approach']) {
		const destination = row[key]; const e = {caller:0,data:{}}; e.game = game; e.data.unit = actor; e.data.tile = at(destination);
		const move = #include('../default/game/event/move_unit');
		test.assert(!#is_defined(move.validate(e))); e.resolved = move.resolve(e);
		f.with_write(() => { move.apply(e); }); f.finish_unit_move(actor.id);
		masks :+ [actor.get_spotting_mask(),target.get_spotting_mask()];
	}
	return {masks:masks};
};
const flight = (row) => {
	const f = world(); f.enable_movement(); const game = f.game; const owner = game.get_player(0);
	const tm = game.get_tm(); const city = tm.get_tile(19,67); const field = row.ship ? tm.get_tile(20,66) : tm.get_tile(21,67);
	const id = 'WORKSHOP_65/5/0/0/1/14/-1'; let jet = null;
	f.with_write(() => {
		game.bm.spawn_base(owner,city,{facilities:['HEADQUARTERS']});
		if (row.ship) {
			tm.apply_terrain([{x:field.x,y:field.y,canonical:{elevation:(0 - 240),is_water:true}}],[]);
			const foil = 'WORKSHOP_127/3/19/0/1/' + #to_string(row.deck ? 7 : (0 - 1)) + '/-1';
			define(game,foil,'water',3); game.um.spawn_unit({def:foil,owner:owner,tile:field,health:1.0,morale:1});
		}
		define(game,id,'air',10);
		jet = game.um.spawn_unit({def:id,owner:owner,tile:city,health:1.0,morale:2});
	});
	const read = () => { return #include('../default/game/unit_abilities').fuel_label(game.um.get_unit(jet.id)); };
	const move = (tile) => {
		const e = {caller:0,data:{}}; e.game = game; e.data.unit = jet; e.data.tile = tile;
		const handler = #include('../default/game/event/move_unit');
		test.assert(!#is_defined(handler.validate(e))); e.resolved = handler.resolve(e);
		f.with_write(() => { handler.apply(e); }); f.finish_unit_move(jet.id);
	};
	if (row.ship) {
		const readings = [read()]; move(field); readings :+ read();
		const command = {caller:0,data:{unit_id:jet.id + 0}}; command.game = game;
		f.with_write(() => { #include('../default/game/event/unit_sentry').apply(command); });
		const sentry = jet.get_order() == 'SENTRY';
		f.with_write(() => { game.advance_turn(2); }); readings :+ read();
		return {fuel:readings,sentry:sentry};
	}
	move(field); move(city); const fuel = [read()];
	if (row.away) { move(field); fuel :+ read(); }
	f.with_write(() => { game.advance_turn(2); }); fuel :+ read();
	return {fuel:fuel,away:game.um.get_unit(jet.id).away_turn};
};
return {support:support,disembark:disembark,spotting:spotting,flight:flight,production:production,movement:movement,air:air,climate:climate,naval:naval,field:field};
