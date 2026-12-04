const behavior = #include('./_behavior');
const replay = #include('./_ai_land_replay');
behavior.scenario('Scout Rover crosses the eastern map seam on ordinary rival turns',() => {
	const result = replay({cities:[[0,19,67],[4,32,20]],units:[[0,'ScoutPatrol',19,67],[4,'ScoutRover',32,20]],farms:false,last:5});
	test.assert(result.rounds[0].roster == [[0,19,67,2,0,0],[4,35,19,0,6,0]]);
	test.assert(result.rounds[3].roster[1] == [4,1,19,0,6,0]);
	test.assert(#sizeof(result.route) == 8);
});
behavior.scenario('Rival Scout visits and opens an adjacent Unity Pod',() => {
	const result = replay({cities:[[0,19,67],[1,1,3]],units:[[0,'ScoutPatrol',19,67],[1,'ScoutPatrol',1,3]],pod:[0,2],farms:false,last:2});
	test.assert(result.rounds[0].roster[1] == [1,0,2,0,3,0]);
	test.assert(result.pod == false);
});
behavior.scenario('Morgan deploys one armored patrol after the loss of the field Scout',() => {
	const f = test.natural_startup_fixture(40,80,'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'],'Citizen');
	f.configure_declared_world(); #include('../default/game/computer_land_orders').configure(game);
	const morgan = game.get_player(3); const tile = game.tm.get_tile(37,53);
	let guard = null; let explorer = null; let reinforcement = null;
	const spawn = () => { return game.um.spawn_unit({def:'ArmoredPatrol',owner:morgan,tile:tile,health:1.0,morale:1}); };
	f.set_declared_turn(25);
	f.with_write(() => {
		game.um.define_unit('ArmoredPatrol',{name:'Synthmetal Sentinels',type:'static',morale:'STANDARD',movement_type:'land',movement_per_turn:1,
			render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
		game.bm.spawn_base(morgan,tile,{facilities:['HEADQUARTERS']});
		explorer = game.um.spawn_unit({def:'ScoutPatrol',owner:morgan,tile:game.tm.get_tile(28,52),health:1.0,morale:1});
		guard = spawn(); guard.set_order('HOLD');
		game.advance_turn(26);
	});
	test.assert(guard.get_tile() == tile && guard.get_order() == 'HOLD' && guard.movement == 0.0);
	// The capture establishes the loss between these snapshots but does not
	// establish its cause. Supply the changed roster as a declared input.
	f.with_write(() => { game.um.despawn_unit(explorer); game.advance_turn(27); });
	test.assert(guard.get_tile().x == 37 && guard.get_tile().y == 51 && guard.get_order() == 'NO_ORDERS');
	f.with_write(() => { game.advance_turn(28); game.advance_turn(29); reinforcement = spawn(); game.advance_turn(30); });
	test.assert(guard.get_tile().x == 37 && guard.get_tile().y == 45);
	test.assert(reinforcement.get_tile() == tile && reinforcement.get_order() == 'HOLD' && reinforcement.movement == 0.0);
});
behavior.scenario('New Hive Scout receives its garrison order in its production round',() => {
	const f = #include('./_computer_production_fixture')(false); const game = f.game;
	#include('../default/game/computer_land_orders').configure(game);
	f.set_declared_turn(4);
	const city = f.base;
	f.with_write(() => {
		game.set_relationship(0,1,0,24); game.set_relationship(1,0,0,24);
		f.computer.add_production_choice('SCOUT_PATROL',{type:'unit',id:'ScoutPatrol',cost:10,cost_rows:1,population_cost:0});
		city.restore_production({choice_id:'SCOUT_PATROL',minerals:8,last_processed_turn:4},'');
		game.um.spawn_unit({def:'ScoutPatrol',owner:f.computer,tile:city.get_tile(),health:1.0,morale:1});
	});
	f.advance();
	test.assert(f.failures == [],#to_string(f.failures));
	const scouts = city.get_tile().get_units();
	test.assert(#sizeof(scouts) == 2,'Resident and produced Scout should both occupy the capital');
	for (actor of scouts) {
		test.assert(actor.get_order() == 'HOLD' && actor.movement == 0.0 && actor.moved_this_turn);
	}
	test.assert(scouts[1].get_production_home() == city.id);
});
behavior.scenario('Stocked Spartan capital dispatches the new Patrol before its Rover',() => {
	const f = test.natural_startup_fixture(40,80,'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'],'Citizen');
	f.configure_declared_world();
	#include('../default/game/computer_land_orders').configure(game);
	const sparta = game.get_player(4); const tile = game.tm.get_tile(32,20); let city = null;
	f.with_write(() => {
		if (!game.um.has_unit_definition('ScoutRover')) {
			game.um.define_unit('ScoutRover',{name:'Scout Rover',morale:'STANDARD',type:'static',movement_type:'land',movement_per_turn:2,
				render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
		}
		city = game.bm.spawn_base(sparta,tile,{name:'Sparta',facilities:['HEADQUARTERS']});
		city.create_pop({type:'DOCTOR'}); city.set('accumulated_nutrients',0);
		sparta.add_production_choice('SCOUT_PATROL',{type:'unit',id:'ScoutPatrol',cost:10,cost_rows:1,population_cost:0});
		city.restore_production({choice_id:'SCOUT_PATROL',minerals:25,last_processed_turn:1},'');
		game.um.spawn_unit({def:'ScoutRover',owner:sparta,tile:tile,health:1.0,morale:1});
	});
	const moves = [];
	game.on('ai_unit_action',(e) => {
		if (e.owner == 4 && e.action == 'move') { moves :+ [game.um.get_unit(e.unit_id).def,e.x + 0,e.y + 0]; }
	});
	game.event('complete_turn',{}); f.process_events();
	test.assert(#sizeof(moves) == 3 && moves[0] == ['ScoutPatrol',34,20] && moves[2] == ['ScoutRover',34,22],#to_string(moves));
	const patrols = game.tm.get_tile(34,20).get_units();
	test.assert(#sizeof(patrols) == 1 && patrols[0].get_production_home() == city.id);
});
