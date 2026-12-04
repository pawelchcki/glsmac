const behavior=#include('./_behavior');
const plans=#include('../default/game/terraforming_automation');
for (route of ['direct','waypoint','encounter']) {
	behavior.scenario('Scout Patrol map orders, ' + route,() => {
		const f=test.natural_startup_fixture(40,80,'flat-arid'); const game=f.game;
		#include('./_natural_startup_mechanics')(f);
		f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'],'Citizen');
		f.configure_declared_world(); f.enable_movement();
		const data={};
		f.with_write(() => {
			const unit=game.um.spawn_unit({def:'ScoutPatrol',owner:game.get_player(0),tile:game.tm.get_tile(19,67),morale:1,health:1.0});
			unit.movement=1.0; data.id=unit.id + 0;
			const dst=route=='encounter' ? game.tm.get_tile(20,68) : game.tm.get_tile(1,3);
			game.um.spawn_unit({def:'ScoutPatrol',owner:game.get_player(1),tile:dst,morale:1,health:1.0});
			game.set_relationship(0,1,0,24); game.set_relationship(1,0,0,24);
		});
		const e={caller:0,data:{unit_id:data.id,expected_epoch:0,command:'patrol',target_x:route=='encounter'?23:15,target_y:route=='encounter'?71:67,
			waypoint_x:route=='waypoint'?17:(0 - 1),waypoint_y:route=='waypoint'?65:(0 - 1)}}; e.game=game;
		const error=plans.validate(e); test.assert(!#is_defined(error),#to_string(error));
		game.event('unit_terraform_plan',e.data); f.process_events();
		const positions=[];
		const expected=route=='direct' ? [[17,67],[15,67],[17,67],[19,67]] : (route=='waypoint' ? [[18,66],[17,65],[16,66],[15,67]] : [[19,69]]);
		for (let i=0;i<#sizeof(expected);i++) {
			if (i>0) {
				f.set_declared_turn(i+1);
				f.with_write(() => { const unit=game.um.get_unit(data.id); unit.movement=1.0; plans.enqueue(game,unit); });
				f.process_events();
			}
			const unit=game.um.get_unit(data.id); test.assert(unit.get_tile().is_locked(),'Patrol move must use the live movement queue');
			f.finish_unit_move(data.id); f.process_events();
			const fresh=game.um.get_unit(data.id); const tile=fresh.get_tile();
			positions :+ [tile.x + 0,tile.y + 0];
			test.assert(positions[i]==expected[i],#to_string(positions));
			if ((route=='waypoint' && i==1) || route=='encounter') { test.assert(fresh.get_order()=='NO_ORDERS'); }
			if (route=='encounter') { test.assert(fresh.get_automation().command=='' && game.get('combat_encounter').stage=='call'); }
		}
		#print('WAVE5_PATROL|' + route + '|' + #json_text_exact(positions));
	});
}
