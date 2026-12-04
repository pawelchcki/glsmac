const behavior = #include('./_behavior');
const sentry = #include('../default/game/event/unit_sentry');
const unload = #include('../default/game/event/unit_unload');
const rate = #include('../default/game/unit_abilities').work_rate;
const actor = (f, name, domain, speed, tile) => {
	const um = f.game.um;
	let result = null;
	f.with_write(() => {
		if (!um.has_unit_definition(name)) {
			um.define_unit(name,{name:name,morale:'SYNTHETIC',type:'static',movement_type:domain,movement_per_turn:speed,
				render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
		}
		const args = {def:name,health:1.0,morale:2}; args.owner = f.owner; args.tile = tile;
		result = um.spawn_unit(args);
	});
	return result;
};
const apply = (f,handler,unit) => {
	const e = {caller:unit.owner + 0,data:{unit_id:unit.id + 0}}; e.game = f.game;
	const error = handler.validate(e); test.assert(!#is_defined(error),#is_defined(error) ? error : '');
	f.with_write(() => { e.applied = handler.apply(e); });
	return e;
};

for (heavy of [false,true]) {
	const enhanced = heavy;
	behavior.scenario(enhanced ? 'Heavy transport carries a third Scout' : 'Loaded Foil releases Scouts and preserves link words', () => {
		const f = test.founding_fixture(); const tile = f.base.get_tile();
		const ship = actor(f,enhanced ? 'WORKSHOP_127/3/19/0/1/19/-1' : 'WORKSHOP_68/3/19/0/1/-1/-1','water',3,tile);
		const scouts = [];
		for (let i = 0; i < 3; i++) {
			const scout = actor(f,'Scout','land',1,tile); scouts :+ scout;
			apply(f,sentry,scout);
		}
		const expected = enhanced ? 3 : 2;
		test.assert(f.game.um.get_unit(ship.id).cargo_count == expected);
		test.assert(ship.cargo_capacity == expected);
		test.assert(f.game.um.get_unit(scouts[2].id).boarded == enhanced);
		const slot = ship.vehicle_slot + 0; const e = apply(f,unload,ship);
		test.assert(f.game.um.get_unit(ship.id).cargo_count == 0);
		test.assert(f.game.um.get_unit(scouts[0].id).carrier == ship.vehicle_slot && scouts[0].get_order() == 'NO_ORDERS');
		f.with_write(() => { unload.rollback(e); });
		test.assert(f.game.um.get_unit(ship.id).cargo_count == expected);
		f.with_write(() => { f.game.um.despawn_unit(ship.id); });
		test.assert(scouts[0].get_order() == 'NO_ORDERS' && !f.game.um.get_unit(scouts[0].id).boarded);
		const replacement = actor(f,'WORKSHOP_68/3/19/0/1/-1/-1','water',3,tile);
		test.assert(replacement.vehicle_slot == slot && replacement.cargo_count == 0);
		apply(f,sentry,scouts[0]);
		test.assert(f.game.um.get_unit(replacement.id).cargo_count == 1 && f.game.um.get_unit(scouts[0].id).carrier == slot);
	});
}
behavior.scenario('Reversing a transport casualty restores its identity and passenger orders', () => {
	const f = test.founding_fixture(); const tile = f.base.get_tile();
	const ship = actor(f,'WORKSHOP_68/3/19/0/1/-1/-1','water',3,tile);
	const scout = actor(f,'Scout','land',1,tile); apply(f,sentry,scout);
	const id = ship.id + 0; const slot = ship.vehicle_slot + 0; const restore = ship.casualty_restorer();
	f.with_write(() => { f.game.um.despawn_unit(id); });
	test.assert(!f.game.um.has_unit(id) && scout.get_order() == 'NO_ORDERS');
	f.with_write(() => { restore(); });
	const passenger = f.game.um.get_unit(scout.id); const restored = f.game.um.get_unit(id);
	test.assert(restored.vehicle_slot == slot && restored.cargo_count == 1);
	test.assert(passenger.carrier == slot && passenger.boarded && passenger.get_order() == 'SENTRY');
});
behavior.scenario('Worker modules apply to their own actions and both design slots', () => {
	const f = test.founding_fixture(); const tile = f.base.get_tile();
	const fungicide = actor(f,'WORKSHOP_65/0/18/0/1/-1/13','land',1,tile);
	const super_former = actor(f,'WORKSHOP_127/0/18/0/1/0/-1','land',1,tile);
	test.assert(rate(fungicide,'farm') == 2 && rate(fungicide,'remove_fungus') == 4);
	test.assert(rate(super_former,'farm') == 4);
});
behavior.scenario('A Needlejet spends its second away turn and can instead refuel on a carrier', () => {
	const f = test.founding_fixture(); const tile = f.game.um.get_unit(f.unit_id).get_tile();
	const jet = actor(f,'WORKSHOP_65/5/0/0/1/-1/-1','air',10,tile); const id = jet.id + 0;
	f.with_write(() => { f.game.advance_turn(2); });
	test.assert(f.game.um.get_unit(id).away_turn);
	const carrier = actor(f,'WORKSHOP_127/3/19/0/1/7/-1','water',3,tile);
	f.with_write(() => { f.game.advance_turn(3); });
	test.assert(!f.game.um.get_unit(id).away_turn && carrier.cargo_count == 0);
	f.with_write(() => { f.game.um.despawn_unit(carrier.id); f.game.advance_turn(4); f.game.advance_turn(5); });
	test.assert(!f.game.um.has_unit(id));
});
behavior.scenario('Sentry over a stock Foil keeps the Needlejet ready while a Carrier accepts it without occupying a berth', () => {
	const f = test.founding_fixture(); f.configure('water');
	const tile = f.game.um.get_unit(f.unit_id).get_tile();
	const ship = actor(f,'WORKSHOP_3/3/19/0/1/-1/-1','water',3,tile);
	const jet = actor(f,'WORKSHOP_65/5/0/0/1/14/-1','air',10,tile);
	apply(f,sentry,jet);
	test.assert(jet.get_order() == 'NO_ORDERS' && ship.cargo_count == 0);
	const carrier = actor(f,'WORKSHOP_127/3/19/0/1/7/-1','water',3,tile);
	apply(f,sentry,jet);
	test.assert(jet.get_order() == 'SENTRY' && f.game.um.get_unit(carrier.id).cargo_count == 0 && jet.carrier == (0 - 1));
});
behavior.scenario('Sentry aircraft travel on a sailing Carrier Deck and an owned airbase refuels an independent Needlejet', () => {
	const f = test.founding_fixture(); f.enable_economy(); f.enable_movement(); f.configure('water');
	const tile = f.game.um.get_unit(f.unit_id).get_tile(); const tm = f.game.get_tm();
	let sea = null; for (next of tile.get_surrounding_tiles()) { if (next != tile && next.get_base() == null) { sea = next; break; } }
	test.assert(sea != null);
	f.with_write(() => { tm.apply_terrain([{x:sea.x,y:sea.y,canonical:{is_water:true,elevation:(0 - 20)}}],[]); });
	const deck = actor(f,'WORKSHOP_127/3/19/0/1/7/-1','water',3,tile);
	const jet = actor(f,'WORKSHOP_65/5/0/0/1/14/-1','air',10,tile); apply(f,sentry,jet);
	f.with_write(() => { deck.move_to_tile(sea,() => {}); }); f.finish_unit_move(deck.id);
	test.assert(jet.get_tile() == sea && jet.get_order() == 'SENTRY' && jet.carrier == (0 - 1) && f.game.um.get_unit(deck.id).cargo_count == 0);
	f.with_write(() => { f.game.um.despawn_unit(deck.id); f.game.advance_turn(2); });
	test.assert(jet.get_order() == 'NO_ORDERS' && f.game.um.get_unit(jet.id).away_turn);
	const terrain = tm.get_terrain_state(sea.x,sea.y);
	terrain.terraforming.airbase = true; terrain.terraforming_owners.airbase = jet.owner + 0;
	f.with_write(() => { tm.apply_terrain([{x:sea.x,y:sea.y,canonical:{is_water:false,elevation:40},terraforming:terrain.terraforming,terraforming_owners:terrain.terraforming_owners}],[]); f.game.advance_turn(3); });
	test.assert(f.game.um.get_unit(jet.id).can_refuel && !f.game.um.get_unit(jet.id).away_turn);
});
behavior.scenario('Loaded Foil carries its Scout across an edge and unloading releases ordinary land movement', () => {
	const f = test.founding_fixture(); f.enable_economy(); f.enable_movement(); f.configure('sea_worker_coast');
	const city = f.base.get_tile(); let shelf = null;
	for (neighbor of city.get_surrounding_tiles()) { if (neighbor.is_water) { shelf = neighbor; break; } }
	test.assert(shelf != null);
	const ship = actor(f,'WORKSHOP_3/3/19/0/1/-1/-1','water',3,city);
	const scout = actor(f,'Scout','land',1,city);
	apply(f,sentry,scout);
	f.with_write(() => { ship.move_to_tile(shelf,() => {}); }); f.finish_unit_move(ship.id);
	test.assert(scout.get_tile() == shelf && f.game.um.get_unit(ship.id).cargo_count == 1);
	const move = #include('../default/game/event/move_unit');
	test.assert(#is_defined(move.validate_at(f.game,f.game.um.get_unit(scout.id),shelf,city)));
	apply(f,unload,ship);
	test.assert(!#is_defined(move.validate_at(f.game,f.game.um.get_unit(scout.id),shelf,city)));
	f.with_write(() => { scout.move_to_tile(city,() => {}); }); f.finish_unit_move(scout.id);
	test.assert(scout.get_tile() == city && ship.get_tile() == shelf && f.game.um.get_unit(scout.id).carrier == ship.vehicle_slot);
});
behavior.scenario('Airdrops spend health and preserve movement across two jumps and undo', () => {
	const f = test.founding_fixture(); f.enable_economy(); f.enable_movement(); f.configure('arid');
	const origin = f.base.get_tile(); const target = f.tile_at(1,1);
	const unit = actor(f,'WORKSHOP_64/0/0/0/1/4/-1','land',1,origin);
	const drop = #include('../default/game/event/unit_airdrop');
	const run = (from,to) => {
		const e = {caller:unit.owner + 0,data:{unit_id:unit.id + 0,turn:f.game.get_turn(),from_x:from.x + 0,from_y:from.y + 0,x:to.x + 0,y:to.y + 0}}; e.game = f.game;
		const error = drop.validate(e); test.assert(!#is_defined(error),#is_defined(error) ? error : '');
		f.with_write(() => { e.applied = drop.apply(e); }); f.finish_unit_move(unit.id); return e;
	};
	run(origin,target); test.assert(#round(unit.health * 10.0) == 8 && unit.movement == 1.0 && unit.get_tile() == target);
	const second = run(target,origin); test.assert(#round(unit.health * 10.0) == 6 && unit.movement == 1.0 && unit.get_tile() == origin);
	f.with_write(() => { drop.rollback(second); }); f.finish_unit_move(unit.id);
	test.assert(unit.get_tile() == target && #round(unit.health * 10.0) == 8);
});
behavior.scenario('Sea Escape Pod founds a water base and the transaction restores the original Pod on undo', () => {
	const f = test.founding_fixture(); f.configure('water');
	const tile = f.game.um.get_unit(f.unit_id).get_tile();
	const pod = actor(f,'SeaEscapePod','water',3,tile); const id = pod.id + 0;
	test.assert(!#is_defined(f.game.validate_found_base(id,pod.owner)));
	test.assert(#is_defined(f.game.validate_found_base(f.unit_id,pod.owner)));
	let receipt = null;
	f.with_write(() => { receipt = f.game.found_base(id,pod.owner,(b) => { return {type:'DOCTOR'}; }); });
	test.assert(tile.get_base() != null && !f.game.um.has_unit(id));
	f.with_write(() => { f.game.rollback_found_base(receipt); });
	test.assert(tile.get_base() == null && f.game.um.get_unit(id).is_water);
});

behavior.scenario('Marine boarding transfers the surviving hull and combat undo restores its owner and health', () => {
	const f = test.natural_startup_fixture(16,16,'flat-arid'); const g = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE'],'Citizen'); f.configure_declared_world();
	const a = g.tm.get_tile(4,4); const b = g.tm.get_tile(6,4);
	const marine = 'WORKSHOP_68/3/0/0/1/26/-1'; const foil = 'WORKSHOP_3/3/19/0/1/-1/-1';
	let ship = null; let target = null;
	f.with_write(() => {
		g.tm.apply_terrain([{x:4,y:4,canonical:{is_water:true,elevation:(0 - 20)}},{x:6,y:4,canonical:{is_water:true,elevation:(0 - 20)}}],[]);
		for (id of [marine,foil]) {
			g.um.define_unit(id,{name:id,morale:'STANDARD',type:'static',movement_type:'water',movement_per_turn:3,
				render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
		}
		ship = g.um.spawn_unit({def:marine,owner:g.get_player(0),tile:a,health:1.0,morale:2});
		target = g.um.spawn_unit({def:foil,owner:g.get_player(1),tile:b,health:0.2,morale:1});
	});
	const attack = #include('../default/game/event/attack_unit');
	const e = {caller:0,data:{},resolved:{capture:true,sequence:[[false,0.1],[true,0.2]],attacker_dead:false,defender_dead:true}};
	e.data.attacker = ship; e.data.defender = target;
	e.game = {am:{show_animations:(rows) => { for (row of rows) { row.oncomplete(); } return 1; },stop_animations:(id) => {}}};
	test.assert(!#is_defined(attack.validate(e)));
	f.with_write(() => { e.applied = attack.apply(e); });
	test.assert(g.um.get_unit(target.id).owner == 0 && #round(target.health * 10.0) == 1 && #round(ship.health * 10.0) == 9);
	f.with_write(() => { attack.rollback(e); });
	test.assert(g.um.get_unit(target.id).owner == 1 && #round(target.health * 10.0) == 2 && ship.health == 1.0 && ship.movement == 3.0);
});

behavior.scenario('Chopper expends one movement per attack and retains a second attack in the same turn', () => {
	const f = test.founding_fixture(); const city = f.base.get_tile();
	const chopper = actor(f,'UnityScoutChopper','air',8,city); const target = actor(f,'Scout','land',1,city);
	const handler = #include('../default/game/event/attack_unit');
	const e = {data:{},resolved:{sequence:[],attacker_dead:false,defender_dead:false}};
	e.data.attacker = chopper; e.data.defender = target;
	e.game = {am:{show_animations:(rows) => { return 1; },stop_animations:(id) => {}}};
	f.with_write(() => { handler.apply(e); e.applied = handler.apply(e); });
	test.assert(chopper.movement == 6.0);
	f.with_write(() => { handler.rollback(e); });
	test.assert(chopper.movement == 7.0);
});

behavior.scenario('Workshop publishes a dual-ability Tactical Needlejet and restores both slots through the native Player codec', () => {
	const f = test.founding_fixture(); f.enable_economy(); const service = #include('../default/game/workshop');
	const technologies = ['Ecology','DocAir','Integ','Neural'];
	const faction = f.owner.id + 1; const slot = faction * 64 + 1;
	const state = service.policy(f.game,'initialize',{faction:faction,technologies:technologies});
	const draft = service.policy(f.game,'open',{state:state,technologies:technologies});
	draft.chassis = 5; draft.weapon = 0; draft.ability1 = 5; draft.ability2 = 14;
	const applied = service.policy(f.game,'apply',{state:state,draft:draft,technologies:technologies});
	test.assert(applied.warning == '' && applied.draft.slot == slot);
	f.with_write(() => {
		const ranks = []; for (let i = 0; i < 7; i++) { ranks :+ {name:'Rank ' + #to_string(i)}; }
		f.game.um.define_moraleset('STANDARD',ranks);
		service.sync(f.game,f.owner,null,applied.state);
	});
	const archived = service.find(f.player_roundtrip(),slot);
	test.assert(archived.name == 'Trained Gun Tactical' && archived.rows == 4 && archived.ability1 == 5 && archived.ability2 == 14);
	const preview = service.policy(f.game,'preview',{state:f.player_roundtrip(),draft:archived});
	test.assert(preview.abilities == 16416 && preview.movement == 8);
});
