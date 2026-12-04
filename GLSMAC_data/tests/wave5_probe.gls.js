const behavior = #include('./_behavior');
const service = #include('../default/game/probe_operations');
const setup = (field, secure) => {
	const f = #include('./_council_fixture')([],1,[]); const game = f.game;
	const owner = game.get_player(0); const donor = game.get_player(1);
	const base = game.tm.get_tile(2,2).get_base();
	const stage = game.tm.get_tile(1,3);
	f.with_write(() => {
		const model = {kind:'civilian',offense:0,defense:1,reactor:1};
		const data = {type:'static',name:'Probe Team',morale:'STANDARD',movement_type:'land',movement_per_turn:2,
			render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}};
		data.combat = model; game.um.define_unit('ProbeTeam',data);
		const rules = game.get('starting_unit_rules'); const scout = rules[2];
		donor.add_production_choice('SCOUT_PATROL',{type:'unit',id:scout.id,cost:10,cost_rows:1,population_cost:0});
		base.restore_production({choice_id:'SCOUT_PATROL',minerals:5,last_processed_turn:1},'');
		const team = game.um.spawn_unit({def:'ProbeTeam',owner:owner,tile:stage,morale:1,health:1.0});
		team.movement = 1.0; f.id = team.id + 0;
		if (field) {
			data.combat = {kind:'conventional',offense:1,defense:1,reactor:1}; data.ability_flags = secure ? 4096 : 0;
			game.um.define_unit('FieldScout',data);
			const victim = game.um.spawn_unit({def:'FieldScout',owner:donor,tile:game.tm.get_tile(3,3),morale:1,health:1.0});
			f.victim = victim.id + 0;
			owner.change_energy(489,11,1);
		}
	});
	f.base = base;
	f.act = (action) => {
		const e = {caller:0,data:{action:action,unit_id:f.id + 0,base_id:field ? 0 : f.base.id + 0,turn:1}};
		if (field) { e.data.target_id = f.victim + 0; }
		e.game = game;
		const reason = service.validate(e); test.assert(!#is_defined(reason),#to_string(reason));
		f.with_write(() => { e.resolved=service.resolve(e); e.applied = service.apply(e); });
		return e;
	};
	f.undo = (e) => { f.with_write(() => { service.rollback(e); }); };
	return f;
};
for (mission of ['infiltrate','drain','sabotage']) {
	behavior.scenario('Operations Director at a rival headquarters: ' + mission, () => {
		const f = setup(false,false); const game = f.game;
		const before = f.credits(); const production = f.base.get_production();
		f.act('begin'); const menu = service.pending(game);
		test.assert(#sizeof(service.choices(menu)) == 6 && menu.stage == 'mission');
		let execution = f.act(mission);
		if (mission == 'infiltrate') {
			test.assert(game.get_relationship(0,1) == 4096 && game.get_relationship(1,0) == 0 && f.credits() == before);
			f.undo(execution); test.assert(game.get_relationship(0,1) == 0); execution = f.act(mission);
		}
		if (mission == 'drain') {
			test.assert(f.credits() == [16,5,10,110,10,10,10] && service.pending(game).amount == 5);
			f.undo(execution); test.assert(f.credits() == before); execution = f.act(mission);
		}
		if (mission == 'sabotage') {
			f.act('specific');
			f.act('production'); f.act('proceed'); test.assert(service.pending(game).stage == 'compromised' && game.um.has_unit(f.id));
			f.act('compromised');
			#print('WAVE5_TRACE|sabotage|' + #json_text_exact({credits:f.credits(),stock:f.base.get_production().minerals,team:game.um.has_unit(f.id)}));
			test.assert(f.credits() == before && f.base.get_production() == production && !game.um.has_unit(f.id));
		} else {
			const phase = service.pending(game).stage; test.assert(game.um.has_unit(f.id));
			const loss = f.act(phase); test.assert(!game.um.has_unit(f.id) && service.pending(game).stage == 'loss');
			f.undo(loss); test.assert(game.um.has_unit(f.id) && service.pending(game).stage == phase);
			f.act(phase); f.act('close'); test.assert(service.pending(game) == null && !game.um.has_unit(f.id));
			#print('WAVE5_TRACE|' + mission + '|' + #json_text_exact({credits:f.credits(),forward:game.get_relationship(0,1),
				reverse:game.get_relationship(1,0),team:game.um.has_unit(f.id)}));
		}
	});
}
for (secure of [false,true]) {
	behavior.scenario('Field subversion and rollback, encrypted=' + #to_string(secure), () => {
		const f = setup(true,secure); const game = f.game;
		f.act('field'); test.assert(service.pending(game).price == (secure ? 14 : 7));
		f.act('close'); test.assert(game.get_player(0).get_energy_state().credits == 500);
		f.act('field'); const capture = f.act('capture');
		const victim = game.um.get_unit(f.victim); const team = game.um.get_unit(f.id);
		test.assert(victim.owner == 0 && victim.get_home_base_id() == f.capital.id && team.get_tile() == victim.get_tile());
		test.assert(game.get_player(0).get_energy_state().credits == (secure ? 486 : 493));
		f.undo(capture);
		test.assert(victim.owner == 1 && victim.get_home_base_id() == 0 && team.get_tile().x == 1 && game.get_player(0).get_energy_state().credits == 500);
	});
}
behavior.scenario('Scout garrisons permit research extraction while defending probes block entry',() => {
	const f=setup(false,false); const game=f.game; const donor=game.get_player(1);
	const guard={};
	f.with_write(() => {
		game.technologies.set(6,[(0 - 1),(0 - 1)],2,[0,0,0,0]);
		game.technologies.set(43,[(0 - 1),(0 - 1)],4,[0,0,0,0]);
		guard.unit=game.um.spawn_unit({def:'ProbeTeam',owner:donor,tile:f.base.get_tile(),morale:1,health:1.0});
	});
	const entry={caller:0,data:{action:'begin',unit_id:f.id,base_id:f.base.id,turn:1}}; entry.game=game;
	test.assert(!#is_defined(service.validate(entry))); f.act('begin');
	test.assert(service.pending(game).stage=='defense'); f.act('close');
	f.with_write(() => {
		game.um.despawn_unit(guard.unit);
		game.um.spawn_unit({def:'ScoutPatrol',owner:donor,tile:f.base.get_tile(),morale:1,health:1.0});
	});
	f.act('begin'); f.act('mission'); test.assert(service.pending(game).stage=='extraction' && !game.technologies.has_tech(43,1));
	f.act('extraction'); test.assert(game.technologies.has_tech(43,1) && game.technologies.has_tech(43,2));
	f.act('acquisition');
	#print('WAVE5_TRACE|procure|' + #json_text_exact({actor:game.technologies.has_tech(43,1),donor:game.technologies.has_tech(43,2),team:game.um.has_unit(f.id)}));
	test.assert(!game.um.has_unit(f.id) && #sizeof(f.base.get_tile().get_units())==1);
});
behavior.scenario('Non-capital subversion moves the garrison, debits the actor and restores ownership',() => {
	const f=setup(false,false); const game=f.game; const donor=game.get_player(1);
	const tile=game.tm.get_tile(2,4); const state={};
	f.with_write(() => {
		f.base=game.bm.spawn_base(donor,tile,{name:'Outpost',facilities:[]}); f.base.create_pop({type:'DOCTOR'});
		donor.add_production_choice('HIVE_GARRISON',{type:'unit',id:'ScoutPatrol',cost:10,cost_rows:1,population_cost:0});
		f.base.restore_production({choice_id:'HIVE_GARRISON',minerals:5,last_processed_turn:1},'');
		state.guard=game.um.spawn_unit({def:'ScoutPatrol',owner:donor,tile:tile,morale:1,health:1.0}).id;
		game.get_player(0).change_energy(489,11,1);
	});
	f.act('begin'); f.act('mind'); const price=service.pending(game).price; const capture=f.act('capture');
	test.assert(f.base.get_owner().id==0 && game.um.get_unit(state.guard).owner==0 && game.um.get_unit(f.id).get_tile()==tile);
	test.assert(game.get_player(0).get_energy_state().credits==500-price && f.base.get_production().choice_id=='' && f.base.get_production().minerals==5);
	f.undo(capture);
	test.assert(f.base.get_owner().id==1 && game.um.get_unit(state.guard).owner==1 && game.get_player(0).get_energy_state().credits==500 && f.base.get_production().choice_id=='HIVE_GARRISON');
});
behavior.scenario('Specific facility sabotage outside headquarters and native restoration',() => {
	const f=setup(false,false); const game=f.game;
	f.with_write(() => {
		game.bm.define_facility('OUTPOST_LAB',{name:'Outpost Lab',description:'Lab',cost:10,render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1}});
		f.base=game.bm.spawn_base(game.get_player(1),game.tm.get_tile(2,4),{name:'Outpost', facilities:['OUTPOST_LAB']});
	});
	f.act('begin'); f.act('sabotage'); f.act('specific'); f.act('facility/OUTPOST_LAB');
	const disruption=f.act('proceed'); test.assert(!f.base.has_facility('OUTPOST_LAB'));
	f.undo(disruption); test.assert(f.base.has_facility('OUTPOST_LAB'));
});
behavior.scenario('Hunter-Seeker protects all cities and field units of its owner',() => {
	const f=setup(false,false); const game=f.game;
	f.with_write(() => {
		game.bm.define_facility('HUNTER_SEEKER',{name:'Hunter-Seeker',description:'Project',cost:10,render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1}});
		game.bm.spawn_base(game.get_player(1),game.tm.get_tile(6,6),{name:'Project city',facilities:['HUNTER_SEEKER']});
	});
	const entry={caller:0,data:{action:'begin',unit_id:f.id,base_id:f.base.id,turn:1}}; entry.game=game;
	test.assert(#is_defined(service.validate(entry)) && service.pending(game)==null && game.um.has_unit(f.id));
	test.assert(f.credits()==[11,10,10,110,10,10,10]);
});
for (secure of [false,true]) {
	behavior.scenario('Ordinary Hive probe action at a held Gaian capital, project=' + #to_string(secure),() => {
		const f=test.natural_startup_fixture(40,80,'flat-arid'); const game=f.game; const ids={};
		#include('./_natural_startup_mechanics')(f);
		f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'],'Citizen');
		f.configure_declared_world(); f.enable_movement();
		const capitals=[[19,67],[1,3],[12,8],[37,53],[32,20],[9,13],[14,60]];
		f.with_write(() => {
			if (secure) { game.bm.define_facility('HUNTER_SEEKER',{name:'The Hunter-Seeker Algorithm',description:'Project',cost:10,
				render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1}}); }
			if (!game.um.has_unit_definition('ProbeTeam')) { game.um.define_unit('ProbeTeam',{type:'static',name:'Probe Team',morale:'STANDARD',
				movement_type:'land',movement_per_turn:2,combat:{kind:'civilian',offense:0,defense:1,reactor:1},
				render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}}); }
			game.um.define_unit('ScoutRover',{type:'static',name:'Scout Rover',morale:'STANDARD',movement_type:'land',movement_per_turn:2,
				combat:{kind:'conventional',offense:1,defense:1,reactor:1},
				render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
			#include('../default/game/probe_rules').configure(game,{pods:{},probes:{}},{id:'ProbeTeam'});
			game.set('computer_combat_enabled',true);
			game.technologies.set(6,[(0 - 1),(0 - 1)],2,[0,0,0,0]);
			game.set_relationship(0,1,0,24); game.set_relationship(1,0,0,24);
			for (player of game.get_players()) {
				const id=player.id + 0; const coord=capitals[id]; const tile=game.tm.get_tile(coord[0],coord[1]);
				const facilities=secure && id==0 ? ['HEADQUARTERS','HUNTER_SEEKER'] : ['HEADQUARTERS'];
				const city=game.bm.spawn_base(player,tile,{name:'Capital ' + #to_string(id),facilities:facilities});
				city.create_pop({type:'DOCTOR'});
				const scout=game.um.spawn_unit({def:id==4?'ScoutRover':'ScoutPatrol',owner:player,tile:tile,morale:1,health:1.0});
				if (id==0) { scout.set_order('HOLD'); ids.guard=scout.id + 0; }
				if (id==1) { ids.home=city.id + 0; }
				if (id!=0 && !game.is_turn_complete(id)) { game.complete_turn(id); }
			}
			const team=game.um.spawn_unit({def:'ProbeTeam',owner:game.get_player(1),tile:game.tm.get_tile(19,69),morale:1,health:1.0});
			team.movement=2.0; ids.team=team.id + 0;
		});
		game.event('complete_turn',{}); f.process_events();
		if (secure) {
			test.assert(service.pending(game)==null);
			f.finish_unit_move(ids.team); f.process_events();
			const s=game.get('combat_encounter'); const tile=game.um.get_unit(ids.team).get_tile();
			test.assert(s.stage=='probe_call' && tile.x==18 && tile.y==68);
			game.event('combat_response',{action:'close',stage:s.stage,actor:s.actor,target:s.target});
			f.process_events(); f.finish_unit_move(ids.team); f.process_events();
		} else {
			const mission=service.pending(game); test.assert(mission.stage=='download' && mission.tech==6 && !game.technologies.has_tech(6,2));
			game.event('probe_operations',{action:'download',unit_id:ids.team,base_id:mission.base_id,turn:mission.turn}); f.process_events();
		}
		const survivor=game.um.get_unit(ids.team); const dst=survivor.get_tile(); const guard=game.um.get_unit(ids.guard);
		test.assert(game.get_turn()==2 && (secure ? (dst.x==17 && dst.y==67) : (dst.x==1 && dst.y==3)));
		test.assert(guard.get_order()=='HOLD' && guard.get_tile().x==19 && guard.get_tile().y==67);
		const cities=[]; for (city of game.bm.get_bases()) { const tile=city.get_tile(); cities :+ [city.get_owner().id + 1,tile.x + 0,tile.y + 0,city.get_size()]; }
		#print('WAVE5_TRACE|' + (secure ? 'protected' : 'guard') + '|' + #json_text_exact({morale:survivor.morale + 0,
			technology:game.technologies.has_tech(6,2),guard_held:guard.get_order()=='HOLD',tile:[dst.x + 0,dst.y + 0],cities:cities,
			at_home:dst.get_base()!=null && dst.get_base().id==ids.home}));
	});
}
behavior.scenario('A defending probe fights and restores both team records on rollback',() => {
	const f=setup(false,false); const game=f.game; const ids={};
	f.with_write(() => {
		ids.guard=game.um.spawn_unit({def:'ProbeTeam',owner:game.get_player(1),tile:f.base.get_tile(),morale:1,health:1.0}).id + 0;
	});
	f.act('begin'); const duel=f.act('duel'); const result=service.pending(game);
	test.assert(result.stage=='duel_result' && result.won==duel.resolved.won);
	const winner=result.won ? f.id : ids.guard; const casualty=result.won ? ids.guard : f.id;
	test.assert(game.um.get_unit(winner).morale==2 && !game.um.has_unit(casualty));
	f.undo(duel);
	test.assert(service.pending(game).stage=='defense' && game.um.get_unit(winner).morale==1 && game.um.get_unit(casualty).morale==1);
});
behavior.scenario('A surviving probe returns to headquarters and restores its staged position',() => {
	const f=setup(false,false); const game=f.game; const team=game.um.get_unit(f.id); const start=team.get_tile();
	f.with_write(() => { team.morale=4; }); f.act('begin'); f.act('drain');
	const e={caller:0,data:{action:'drained',unit_id:f.id,base_id:f.base.id + 0,turn:1},resolved:{survived:true}}; e.game=game;
	test.assert(!#is_defined(service.validate(e)));
	f.with_write(() => { e.applied=service.apply(e); });
	const returned=game.um.get_unit(f.id);
	test.assert(service.pending(game).stage=='survived' && returned.get_tile()==f.capital.get_tile() && returned.morale==5 && returned.movement==0.0,#to_string([service.pending(game).stage,returned.get_tile().x,returned.morale,returned.movement]));
	f.undo(e); const restored=game.um.get_unit(f.id); test.assert(service.pending(game).stage=='drained' && restored.get_tile()==start && restored.morale==4,#to_string([service.pending(game).stage,restored.get_tile().x,restored.morale]));
});
