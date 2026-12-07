const behavior=#include('./_behavior');
const attack=#include('../default/game/event/attack_unit');
const guns=#include('../default/game/event/bombard_tile');
const approach=#include('../default/game/combat_encounter');
const ai=#include('../default/game/computer_combat');
const patrol=#include('../default/game/patrol');
const setup=(flags,damage) => {
	const f=#include('./_council_fixture')([],1,[]); const game=f.game;
	f.with_write(() => {
		const data={name:'Infantry',type:'static',morale:'STANDARD',movement_type:'land',movement_per_turn:1,
			render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0},combat:{kind:'conventional',offense:1,defense:1,reactor:1},ability_flags:flags};
		game.um.define_unit('W5Scout',data); data.ability_flags=0; game.um.define_unit('W5Target',data);
		f.a=game.um.spawn_unit({def:'W5Scout',owner:game.get_player(0),tile:game.tm.get_tile(3,5),morale:0,health:1.0});
		f.d=game.um.spawn_unit({def:'W5Target',owner:game.get_player(1),tile:game.tm.get_tile(4,6),morale:1,health:damage});
		f.a.movement=1.0; f.d.movement=1.0;
		game.set('combat_odds',true);
	});
	f.e={caller:0,data:{}}; f.e.game=game; f.e.data.attacker=f.a; f.e.data.defender=f.d; f.e.data.tile=f.d.get_tile();
	return f;
};
behavior.scenario('Scout spotting, odds reservation, cancellation and repeated approach',() => {
	const f=setup(0,1.0); const e=f.e;
	test.assert(!#is_defined(approach.validate(e)));
	f.with_write(() => { approach.approach(e); });
	test.assert(approach.pending(f.game)==null && f.a.movement==1.0);
	f.with_write(() => { approach.approach(e); });
	const s=approach.pending(f.game); test.assert(s.stage=='odds' && s.odds.numerator==12 && s.odds.denominator==7);
	test.assert(f.a.movement==0.0 && f.a.health==1.0 && f.d.health==1.0);
	#print('WAVE5_TRACE|quote|' + #json_text_exact([s.odds.numerator,s.odds.denominator]));
	const r={caller:0,data:{action:'cancel',stage:'odds',actor:s.actor,target:s.target}}; r.game=f.game;
	test.assert(!#is_defined(approach.response_error(r)));
	f.with_write(() => { approach.response(r); });
	test.assert(f.game.um.get_unit(f.a.id).movement==1.0 && approach.pending(f.game).stage=='call');
	r.data.action='close'; r.data.stage='call'; f.with_write(() => { approach.response(r); });
	test.assert(approach.pending(f.game)==null);
	e.data.attacker=f.game.um.get_unit(f.a.id); f.with_write(() => { approach.approach(e); }); test.assert(approach.pending(f.game).stage=='odds');
});
behavior.scenario('Ranged fire applies nonlethal collateral to a stack and restores its receipt',() => {
	const f=setup(32768,1.0); const e=f.e; const game=f.game;
	const second=game.tm.get_tile(5,7); test.assert(guns.range(f.a.get_tile(),second)==2);
	test.assert(!#is_defined(guns.validate(e)) && #is_defined(attack.validate(e)));
	f.with_write(() => {
		const extra=game.um.spawn_unit({def:'W5Target',owner:game.get_player(1),tile:f.d.get_tile(),morale:1,health:0.6});
		e.resolved=guns.resolve(e); test.assert(e.resolved.duel==0 && #sizeof(e.resolved.hits)==2);
		e.applied=guns.apply(e); test.assert(f.a.movement==0.0 && f.a.moved_this_turn && extra.health>0.0 && f.d.health>0.0);
		guns.rollback(e); test.assert(f.a.movement==1.0 && !f.a.moved_this_turn && f.d.health==1.0);
	});
});
behavior.scenario('Opposing artillery replaces collateral with a weapon duel',() => {
	const f=setup(32768,1.0);
	f.with_write(() => {
		const gun=f.game.um.spawn_unit({def:'W5Scout',owner:f.game.get_player(1),tile:f.d.get_tile(),morale:1,health:1.0});
		const r=guns.resolve(f.e); test.assert(r.duel==gun.id && #sizeof(r.battle.sequence)>0 && !#is_defined(r.hits));
	});
});
behavior.scenario('Patrol chooses the direct edge or the first diagonal leg',() => {
	const f=setup(0,1.0); const game=f.game;
	const base={phase:1,target_x:15,target_y:5,origin_x:3,origin_y:5,waypoint_x:(0 - 1),waypoint_y:(0 - 1)};
	const direct=patrol.decision(game,f.a,base,() => { return null; }); test.assert(direct.x==1 && direct.y==5);
	base.phase=0; base.waypoint_x=1; base.waypoint_y=3;
	const via=patrol.decision(game,f.a,base,() => { return null; }); test.assert(via.x==2 && via.y==4);
	test.assert(patrol.advance(game,f.a,base,{x:1,y:3}) && base.phase==1);
});
behavior.scenario('The combat menu, modal and shortcut modules load on the WASM interpreter',() => {
	test.assert(#typeof(#include('../default/ui/parts/game/popup/combat_report').attach)=='Callable');
	test.assert(#typeof(#include('../default/ui/parts/game/menu/combat_orders'))=='Callable');
});
behavior.scenario('Unguarded one-citizen headquarters seizure and native restoration',() => {
	const f=#include('./_council_fixture')([],1,[]); const game=f.game; const data={};
	f.with_write(() => {
		const actor=game.um.spawn_unit({def:'ScoutPatrol',owner:game.get_player(1),tile:game.tm.get_tile(1,3),morale:1,health:1.0});
		actor.movement=1.0; data.actor=actor; data.id=f.capital.id + 0;
		game.set_relationship(0,1,0,24); game.set_relationship(1,0,0,24);
	});
	const order=ai.proposal(game,data.actor); test.assert(order.order=='seize' && order.x==0 && order.y==2);
	const city=f.capital; const e={caller:1,data:{},resolved:{is_movement_successful:true}}; e.game=game; e.data.unit=data.actor; e.data.tile=city.get_tile();
	const seizure=#include('../default/game/capital_seizure'); test.assert(!#is_defined(seizure.validate(e)));
	f.enable_movement(); f.with_write(() => { e.applied=seizure.apply(e); });
	f.finish_unit_move(data.actor.id);
	test.assert(#sizeof(game.bm.get_bases())==6 && approach.pending(game).stage=='seizure' && f.credits()==[6,15,10,110,10,10,10]);
	f.with_write(() => { seizure.rollback(e); }); f.finish_unit_move(data.actor.id);
	const restored=game.tm.get_tile(0,2).get_base();
	test.assert(restored.id==data.id && restored.get_size()==1 && restored.has_facility('HEADQUARTERS') && #sizeof(game.bm.get_bases())==7);
	test.assert(f.credits()==[11,10,10,110,10,10,10] && approach.pending(game)==null);
	f.with_write(() => {
		data.scout=game.um.spawn_unit({def:'ScoutPatrol',owner:game.get_player(0),tile:game.tm.get_tile(0,4),morale:1,health:1.0}).id + 0;
		e.data.tile=restored.get_tile(); e.applied=seizure.apply(e);
	});
	f.finish_unit_move(data.actor.id); const notice=approach.pending(game);
	test.assert(notice.amount==5 && game.um.has_unit(data.scout));
	const ok={caller:0,data:{stage:'seizure',action:'ok',actor:notice.actor,target:notice.target}}; ok.game=game;
	f.with_write(() => { ok.applied=approach.response(ok); }); f.process_events();
	test.assert(!game.um.has_unit(data.scout) && game.get('eliminated_0')==true);
	test.assert(!game.get_player(0).is_alive());
	test.assert(#include('../default/game/event/complete_turn').validate(ok)=='Faction eliminated');
	const alive=[]; for (player of game.get_players()) { alive :+ (game.get('eliminated_' + #to_string(player.id))!=true); }
	#print('WAVE5_TRACE|seizure|' + #json_text_exact({alive:alive,bases:#sizeof(game.bm.get_bases()),scout:game.um.has_unit(data.scout)}));
	f.with_write(() => { approach.undo_response(ok); });
	test.assert(game.get_player(0).is_alive() && approach.pending(game).stage=='seizure');
});
behavior.scenario('Human defender promotion retains the casualty until acknowledgement',() => {
	const f=setup(0,0.4); const game=f.game; const stages=[]; const queue={};
	const a=f.d; const d=f.a;
	f.with_write(() => { a.health=1.0; d.health=0.4; d.morale=1; });
	const facade={}; facade.um=game.um; facade.get_player=(id) => { return #is_defined(id) ? game.get_player(id) : game.get_player(); };
	facade.get_turn=() => { return game.get_turn(); };
	facade.set=(k,v) => { game.set(k,v); };
	facade.trigger=(name,s) => { stages :+ s.stage + ''; };
	facade.am={show_animations:(rows) => { queue.rows=rows; return 1; }};
	const e={caller:1,data:{present:true},resolved:{sequence:[[true,0.3],[false,1.0]],attacker_dead:true,defender_dead:false}};
	e.game=facade; e.data.attacker=a; e.data.defender=d;
	const aid=a.id + 0; const did=d.id + 0;
	f.with_write(() => { e.applied=attack.apply(e); for (row of queue.rows) { row.oncomplete(); } });
	test.assert(stages==['battle','destroyed','promotion'] && game.um.has_unit(aid) && game.um.get_unit(aid).health==0.0);
	test.assert(game.um.get_unit(did).morale==2 && #round(game.um.get_unit(did).health*10.0)==1);
	const dispatch=(action) => {
		const s=approach.pending(game); const r={caller:0,data:{action:action,stage:s.stage,actor:s.actor,target:s.target}}; r.game=game;
		test.assert(!#is_defined(approach.response_error(r))); f.with_write(() => { approach.response(r); }); f.process_events();
	};
	dispatch('ok'); test.assert(!game.um.has_unit(aid) && approach.pending(game).stage=='milestone');
	dispatch('back'); test.assert(approach.pending(game).stage=='gallery'); dispatch('close'); test.assert(approach.pending(game)==null);
	#print('WAVE5_TRACE|promotion|' + #json_text_exact({morale:game.um.get_unit(did).morale + 0,
		damage:10-#round(game.um.get_unit(did).health*10.0),attacker:game.um.has_unit(aid)}));
});
behavior.scenario('Rival combat chooses faction order when a lower slot has a newer vehicle',() => {
	const f=#include('./_council_fixture')([],1,[]); const game=f.game; const calls=[];
	f.with_write(() => {
		const target=game.um.spawn_unit({def:'ScoutPatrol',owner:game.get_player(0),tile:game.tm.get_tile(2,6),morale:1,health:0.4});
		target.set_order('HOLD');
		for (owner of [6,1]) {
			const x=owner==6 ? 3 : 1;
			const actor=game.um.spawn_unit({def:'ScoutPatrol',owner:game.get_player(owner),tile:game.tm.get_tile(x,5),morale:1,health:1.0});
			actor.movement=1.0; game.set_relationship(0,owner,0,24); game.set_relationship(owner,0,0,24);
		}
		game.set('computer_combat_enabled',true);
	});
	const queue={}; for (key in game) { queue[key]=game[key]; }
	queue.event=(name,order) => { calls :+ [name,game.um.get_unit(order.unit_id).owner + 0]; };
	test.assert(ai.enqueue(queue) && calls==[['computer_combat',1]]);
});
for (branch of ['scout-attack','psi-return','psi-attack','gun-range','gun-return']) {
	behavior.scenario('Rival decision at the recorded Hive and Gaian tiles, ' + branch,() => {
		const f=#include('./_council_fixture')([],1,[]); const game=f.game; const ids={};
		const gun=branch=='gun-range' || branch=='gun-return'; const far=branch=='gun-range';
		f.with_write(() => {
			const model={type:'static',name:gun?'Laser Artillery':'Mind Worms',morale:'STANDARD',movement_type:'land',movement_per_turn:1,
				render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0},
				combat:{kind:gun?'conventional':'psi',offense:gun?2:(0 - 1),defense:gun?1:(0 - 1),reactor:1},ability_flags:gun?32768:0};
			const id=gun?'LaserArtillery':(branch=='scout-attack'?'ScoutPatrol':'MindWorms');
			if (!game.um.has_unit_definition(id)) { game.um.define_unit(id,model); }
			game.bm.spawn_base(game.get_player(1),game.tm.get_tile(1,3),{name:'The Hive',facilities:['HEADQUARTERS']});
			const actor=game.um.spawn_unit({def:id,owner:game.get_player(1),tile:game.tm.get_tile(1,5),morale:1,health:1.0});
			actor.movement=1.0; ids.actor=actor.id + 0;
			const tile=far ? game.tm.get_tile(3,3) : game.tm.get_tile(2,6);
			const target=game.um.spawn_unit({def:'ScoutPatrol',owner:game.get_player(0),tile:tile,morale:1,
				health:gun?1.0:(branch=='psi-attack'?0.1:0.4)}); target.set_order('HOLD'); ids.target=target.id + 0;
			game.set_relationship(0,1,0,24); game.set_relationship(1,0,0,24); game.set('computer_combat_enabled',true);
		});
		const actor=game.um.get_unit(ids.actor); const target=game.um.get_unit(ids.target); const order=ai.proposal(game,actor);
		test.assert(order.target_id==ids.target);
		const attacking=branch=='psi-attack' || branch=='scout-attack';
		test.assert(order.order==(far ? 'range' : (attacking ? 'attack' : 'return')));
		if (branch!='scout-attack') {
			#print('WAVE5_TRACE|' + branch + '|' + #json_text_exact({committed:order.order=='attack',destination:[order.x,order.y]}));
		}
		if (far) {
			const counted=[]; game.on('artillery_evaluation',(s) => { counted :+ [s.x + 0,s.y + 0]; });
			game.event('complete_turn',{}); f.process_events();
			test.assert(game.get_turn()==2 && #sizeof(counted)==6 && actor.movement==1.0 && target.health==1.0);
			#print('WAVE5_TRACE|artillery-actions|' + #json_text_exact(counted));
		}
		if (order.order=='return') {
			f.enable_movement(); game.event('complete_turn',{}); f.process_events();
			f.finish_unit_move(ids.actor); f.process_events();
			const tile=actor.get_tile();
			test.assert(game.get_turn()==2 && tile.x==order.x && tile.y==order.y);
		}
		if (branch=='psi-attack') {
			const facade={}; facade.um=game.um; facade.get_player=(id) => { return #is_defined(id) ? game.get_player(id) : game.get_player(); };
			const state={}; facade.am={show_animations:(rows) => { state.rows=rows; return 1; }};
			facade.trigger=(name,s) => { if (s.stage=='destroyed') { state.hud=[s.attacker_psi,s.attacker_power,s.defender_psi,s.defender_power,s.attacker_strength,s.defender_strength]; } };
			facade.event=(name,data) => { test.assert(name=='despawn_unit'); game.um.despawn_unit(data.unit); };
			const e={caller:1,data:{present:true},resolved:{sequence:[[false,0.3],[true,0.1]],attacker_dead:false,defender_dead:true}};
			e.game=facade; e.data.attacker=actor; e.data.defender=target;
			f.with_write(() => { attack.apply(e); for (row of state.rows) { row.oncomplete(); } });
			test.assert(state.hud==[3,7,2,0,'0.65','1.75'] && !game.um.has_unit(ids.target));
			#print('WAVE5_TRACE|psi-hud|' + #json_text_exact(state.hud));
		}
		if (branch=='scout-attack') {
			const entries=[]; game.on('combat_presentation',(s) => {
				if (s.stage=='battle') {
					const a=game.um.get_unit(s.actor); const d=game.um.get_unit(s.target); const at=a.get_tile();
					entries :+ [game.get_turn() + 0,a.owner + 1,d.owner + 1,at.x + 0,at.y + 0,s.x + 0,s.y + 0,
						10 - s.attacker_power,10 - s.defender_power];
				}
			});
			// Keep the normal turn, AI and combat handlers. The headless fixture
			// provides the first animation frame without loading a sprite atlas.
			const view={}; for (key in game) { view[key]=game[key]; }
			view.am={show_animations:(rows,after) => { test.assert(#sizeof(rows)>0); return 1; }};
			view.event=(name,data) => {
				test.assert(name=='computer_combat');
				const e={caller:0}; e.game=view; e.data=data;
				test.assert(!#is_defined(ai.validate(e))); e.resolved=ai.resolve(e); ai.apply(e);
			};
			const end={caller:0,data:{}}; end.game=view;
			f.with_write(() => { #include('../default/game/event/complete_turn').apply(end); });
			test.assert(#sizeof(entries)==1 && actor.movement==0.0);
			#print('WAVE5_TRACE|scout-attack-entry|' + #json_text_exact(entries));
		}
	});
}
behavior.scenario('SFX preference gates calls, battle and promotion cues, including amphibious combat',() => {
	const report=#include('../default/ui/parts/game/popup/combat_report');
	const hooks={}; const panel={hide:() => {},show:() => {},clear:() => {}};
	panel.panel=(style) => { return panel; }; panel.text=(style) => { return {}; };
	const manager={popups:{combat_report:{el:{listen:(who,key,callback) => { hooks[key]=callback; }}}},show:(id,done) => {},set:(id,s) => {}};
	for (on of [true,false]) {
		const signals=[]; const p={ui:{root:panel},glsmac:{sfx_enabled:() => { return on; }},game:{
			trigger:(key,s) => { if (s.enabled) { signals :+ s.cue + ''; } },um:{has_unit:(id) => { return false; }},
			get_player:() => { return {id:0}; }}};
		report.attach(p,manager);
		hooks.combat_presentation({stage:'call',x:1,y:3});
		hooks.combat_presentation({stage:'promotion',x:1,y:3});
		#print('WAVE5_TRACE|audio-' + (on ? 'on' : 'off') + '|' + #json_text_exact([#sizeof(signals)>0,#sizeof(signals)==2]));
		hooks.combat_presentation({stage:'battle',attacker_owner:0,actor:1,target:2,attacker:'Marines',defender:'Scout',
			attacker_power:10,defender_power:10,attacker_psi:0,defender_psi:0,x:1,y:3,sound:'amphibious'});
		test.assert(signals==(on ? ['call','promotion','amphibious'] : []));
	}
});
behavior.scenario('Reactor pools and a faster field defender disengaging to an unoccupied tile',() => {
	const f=setup(0,1.0); const game=f.game; const data={};
	f.with_write(() => {
		const tile=f.d.get_tile(); game.um.despawn_unit(f.d);
		game.um.define_unit('FastFusion',{name:'Rover',type:'static',morale:'STANDARD',movement_type:'land',movement_per_turn:2,
			render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0},combat:{kind:'conventional',offense:1,defense:1,reactor:2}});
		data.d=game.um.spawn_unit({def:'FastFusion',owner:game.get_player(1),tile:tile,morale:1,health:0.55});
	});
	const facade={}; facade.get_tm=() => { return game.tm; }; facade.random={get_float:(lo,hi) => { return lo==0.0 ? 0.0 : 0.2; }};
	const e={caller:0,data:{}}; e.game=facade; e.data.attacker=f.a; e.data.defender=data.d;
	const r=attack.resolve(e); test.assert(!r.attacker_dead && !r.defender_dead && r.retreat!=null);
	test.assert(#sizeof(r.sequence)==2 && #round(r.sequence[0][1]*20.0)==2 && #round(r.sequence[1][1]*10.0)==2);
	const dst=game.tm.get_tile(r.retreat.x,r.retreat.y); test.assert(game.tm.get_distance(f.a.get_tile(),dst)>1 && #sizeof(dst.get_units())==0);
});
behavior.scenario('Conventional and amphibious attacks select their sound and reject unmodified infantry at sea',() => {
	const mocks=#include('./_gameplay_mocks');
	const e=mocks.event([]); const a=e.data.attacker; const d=e.data.defender;
	a.definition.combat={kind:'conventional',offense:1,defense:1,reactor:1}; d.definition.combat=a.definition.combat;
	a.definition.ability_flags=0; a.tile.is_land=false; a.tile.is_water=true;
	test.assert(attack.validate(e)=='Attacking from sea requires Amphibious Pods'); a.definition.ability_flags=8;
	test.assert(!#is_defined(attack.validate(e)));
	const animations={}; e.game.am={show_animations:(rows) => { animations.hit=rows[0].id + ''; return 1; }};
	e.resolved={sequence:[[true,0.1]],defender_dead:false,attacker_dead:false}; attack.apply(e);
	test.assert(animations.hit=='ATTACK_AMPHIBIOUS'); a.tile.is_land=true; a.tile.is_water=false; a.movement=1.0; attack.apply(e);
	test.assert(animations.hit=='ATTACK_CONVENTIONAL');
});
behavior.scenario('Native sound actor supplies silence and signal from the shipped combat PCM',() => {
	for (enabled of [true,false]) {
		const idle=test.combat_effect_signal('conventional',enabled,false);
		const fighting=test.combat_effect_signal('conventional',enabled,true);
		test.assert(!idle && fighting==enabled);
		for (cue of ['amphibious','artillery']) { test.assert(test.combat_effect_signal(cue,enabled,true)==enabled); }
		#print('WAVE5_TRACE|pcm-' + (enabled ? 'on' : 'off') + '|' + #json_text_exact([idle,fighting]));
	}
});
