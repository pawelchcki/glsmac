const behavior = #include('./_behavior');
const fixture = #include('./_council_fixture');
const cases = [];
const scenario = #include('../default/game/world/stock_scenario');
const register = (name,run) => { cases :+ {name:name,run:run}; };
const advance = (f) => {
	const turn = f.game.get_turn();
	f.game.event('complete_turn',{}); f.process_events();
	test.assert(f.game.get_turn() == turn + 1,'Expected an ordinary completed turn');
};
register('economic proposal, refund, twenty elapsed years and continuation',() => {
	const f = fixture([61],1,[]); const game = f.game; const player = game.get_player();
	const balance = (credits) => {
		f.with_write(() => { const before = player.get_energy_state().credits; player.change_energy(credits - before,before,game.get_turn()); });
	};
	balance(999); test.assert(!game.victory.quote(0).available);
	game.event('energy_market',{turn:1,cost:1000}); f.process_events(); test.assert(player.get_energy_state().credits == 999);
	balance(1000); const proposal = game.victory.quote(0); test.assert(proposal == {available:true,cost:1000,deadline:21});
	test.assert(game.victory.market(0) == {stake:0,deadline:0} && player.get_energy_state().credits == 1000);
	f.with_write(() => {
		const token = game.victory.invest(0,1,1000); game.victory.refund(0,1,21,token);
	});
	test.assert(player.get_energy_state().credits == 1000 && game.victory.market(0).stake == 0);
	game.event('energy_market',{turn:1,cost:1000}); f.process_events();
	test.assert(!game.victory.quote(0).available && player.get_energy_state().credits == 0);
	for (let turn = 1; turn <= 21; turn++) {
		const markets = [];
		for (p of game.get_players()) {
			const market = game.victory.market(p.id);
			test.assert(market.stake == (p.id == 0 ? 1000 : 0) && market.deadline == (p.id == 0 ? 21 : 0));
			markets :+ [market.deadline + 0,market.stake + 0];
		}
		const result = game.victory.view();
		#print('VICTORY_CHECK market ' + #json_text_exact({turn:game.get_turn(),markets:markets,kind:result.kind}));
		test.assert(result.kind == (turn == 21 ? 'economic' : ''));
		if (turn < 21) { advance(f); }
	}
	test.assert(game.victory.view().winner == 0 && !game.victory.view().continued);
	game.event('complete_turn',{}); f.process_events(); test.assert(game.get_turn() == 21);
	game.event('victory_continue',{turn:21}); f.process_events(); advance(f);
	test.assert(game.victory.view().turn == 21 && game.victory.view().continued);
	f.retire();
});
register('economist confirmation defaults to No and shows the estimate after acceptance',() => {
	const f = fixture([61],1,[]); const game = f.game; const player = game.get_player();
	let page = null; const handlers = {};
	const owner = {on:(name,fn) => {},listen:(ignored,name,fn) => { handlers[name] = fn; }};
	const menu = {headers:[{id:'hq',market:{source_index:2,shortcut:'CTRL-E',label:'Corner Global Energy Market'},entries:[]}],menus:{left_menu:{}},close_all:() => {}};
	menu.menus.left_menu.el = owner;
	const popup = {is_shown:() => { return page != null; },clear:() => { page = null; },set:(id,value) => { page = value; },show:(id) => {}};
	const p = {modules:{},shortcut_handlers:[]}; p.game = game; p.modules.menu = menu; p.modules.popup = popup;
	#include('../default/ui/parts/game/victory')(p);
	menu.prepare_victory('hq'); test.assert(#sizeof(menu.headers[0].entries) == 0 && page == null);
	f.with_write(() => { player.change_energy(989,11,1); });
	menu.prepare_victory('hq'); const command = menu.headers[0].entries[0];
	test.assert(command.open() && page.id == 'energy_market' && #sizeof(page.rows) == 2);
	page.buttons[0].run(0);
	test.assert(page == null && player.get_energy_state().credits == 1000 && game.victory.market(0).stake == 0);
	command.open(); page.buttons[0].run(1); f.process_events();
	handlers.event_result({name:'energy_market',caller:0,success:true,data:{turn:1,cost:1000}});
	test.assert(page.id == 'energy_market_approved' && page.message == 'Excellent! I estimate that Planet will be ours in M.Y. 2121!');
	page.buttons[0].run(0); test.assert(page == null && player.get_energy_state().credits == 0);
	f.retire();
});
register('Conquer deadline counts objectives and continuing keeps the same world',() => {
	const f = test.natural_startup_fixture(48,48,'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['SPARTANS','GAIANS','HIVE','UNIVERSITY','MORGANITES','BELIEVERS','PEACEKEEPERS'],'Citizen');
	f.configure_declared_world(); scenario.prepare(game,'conquer'); f.process_events();
	f.with_write(() => { scenario.start(game,'conquer'); game.victory.configure(0,1,2170,3,100,100,1,false,true); });
	const before = game.victory.view(); test.assert(before.kind == '' && before.objectives == 1 && game.get_year() == 2169);
	const positions = () => {
		const rows = []; for (u of game.um.get_units()) { const tile = u.get_tile(); rows :+ [u.id + 0,u.owner + 0,tile.x + 0,tile.y + 0,u.get_terraform_home()]; }
		return rows;
	};
	const roster = positions(); advance(f);
	const after = game.victory.view();
	test.assert(after.kind == 'scenario_defeat' && after.turn == 2 && after.objectives == 1 && after.cheated);
	test.assert(#sizeof(game.bm.get_bases()) == 6 && #sizeof(roster) == 9 && positions() == roster);
	test.assert(game.tm.get_tile(5,19).get_base().get_production().choice_id == 'COLONY_POD');
	#print('VICTORY_CHECK deadline ' + #json_text_exact({year:game.get_year(),count:after.objectives}));
	game.event('victory_continue',{turn:2}); f.process_events();
	test.assert(game.get_turn() == 2 && game.victory.view().continued && game.tm.get_tile(28,12).get_base().get_owner().id == 1);
	f.retire();
});
register('Supreme Leader passage becomes an authoritative ending',() => {
	const f = fixture([41],22,[1,2,3,4,5,6]);
	f.act('open',1); const vote = f.act('vote',(0 - 1)); f.act('ack',0);
	const after = f.game.victory.view();
	test.assert(vote.winner == 0 && after.winner == vote.winner && after.kind == 'diplomatic' && after.turn == 1);
	#print('VICTORY_CHECK council ' + #json_text_exact({weights:vote.weights,votes:vote.votes,winner:after.winner}));
	f.game.event('victory_continue',{turn:1}); f.process_events(); advance(f);
	test.assert(f.game.victory.view().turn == 1 && f.game.victory.view().continued);
	f.retire();
});
register('cooperative victory requires reciprocal pacts across every surviving faction',() => {
	const f = fixture([],1,[]); const game = f.game;
	f.with_write(() => { game.victory.configure((0-1),(0-1),2600,9999,0,0,0,true,false); });
	for (let a = 0; a < 7; a++) { for (let b = 0; b < 7; b++) {
		if (a != b && !(a == 5 && b == 6)) { f.declare_relationship(a,b,[9,0,0,0,0,(0-1)]); }
	} }
	advance(f); test.assert(game.victory.view().kind == '');
	f.declare_relationship(5,6,[9,0,0,0,0,(0-1)]);
	advance(f); test.assert(game.victory.view().kind == 'cooperative');
	f.retire();
});
register('Explore and Expand opens in MY2112 and counts the home base objective',() => {
	const f = test.natural_startup_fixture(48,48,'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['SPARTANS','GAIANS','HIVE','UNIVERSITY','MORGANITES','BELIEVERS','PEACEKEEPERS'],'Citizen');
	f.configure_declared_world(); scenario.prepare(game,'explore'); f.process_events();
	f.with_write(() => { scenario.start(game,'explore'); });
	const base = game.tm.get_tile(22,26).get_base(); const rovers = game.um.get_units_of_type('ScenarioDesign320'); const rover = rovers[0];
	test.assert(game.get_year() == 2112 && game.get_player().get_energy_state().credits == 120);
	test.assert(base.name == 'Sparta Command' && base.get_production().choice_id == 'COLONY_POD' && base.get_production().minerals == 22);
	test.assert(rover.get_tile().x == 24 && rover.get_tile().y == 24 && rover.get_terraform_home() == base.id && rover.movement == 2.0);
	const cities = []; const units = []; const home_ids = {};
	for (city of game.bm.get_bases()) {
		const tile = city.get_tile(); const recipe = city.get_production();
		cities :+ [city.name,city.get_owner().get_faction().id,tile.x,tile.y,city.get_size(),recipe.choice_id + '',recipe.minerals + 0];
		const key = #to_string(city.id); home_ids[key] = city.name;
	}
	for (actor of game.um.get_units()) {
		const tile = actor.get_tile(); const native = actor.planet_owned == true; const home = #to_string(actor.get_terraform_home());
		units :+ [actor.get_def().name,native ? 'PLANET' : actor.get_owner().get_faction().id,tile.x,tile.y,
			native ? '' : home_ids[home],actor.get_order() == 'HOLD'];
	}
	#print('VICTORY_CHECK explore_actors ' + #json_text_exact({cities:cities,units:units}));
	const view = game.victory.view(); test.assert(view.objectives == 1 && view.required_objectives == 4 && view.kind == '');
	#print('VICTORY_CHECK explore ' + #json_text_exact({year:game.get_year(),credits:game.get_player().get_energy_state().credits,
		count:view.objectives,required:view.required_objectives,x:rover.get_tile().x,y:rover.get_tile().y}));
	f.retire();
});
register('Do or Die conquest ends at the following turn and defeat belongs to the player who lost the last base',() => {
	for (human_wins of [true,false]) {
		const f = test.natural_startup_fixture(16,16,'flat-arid'); const game = f.game;
		#include('./_natural_startup_mechanics')(f);
		f.initialize_declared_players(['SPARTANS','GAIANS'],'Citizen'); f.configure_declared_world();
		f.enable_movement(); game.get_settings().global.rules.set_do_or_die(true);
		const a = human_wins ? 0 : 1; const b = human_wins ? 1 : 0;
		const target = game.tm.get_tile(8,8); const approach = game.tm.get_tile(8,10);
		f.declare_relationship(a,b,[24,0,0,0,0,(0-1)]); f.declare_relationship(b,a,[24,0,0,0,0,(0-1)]);
		let scout = null;
		f.with_write(() => {
			const city = game.bm.spawn_base(game.get_player(b),target,{facilities:[]});
			city.create_pop({type:'DOCTOR'}); city.create_pop({type:'DOCTOR'});
			const row = {def:'ScoutPatrol',morale:1,health:1.0}; row.owner = game.get_player(a); row.tile = approach;
			scout = game.um.spawn_unit(row);
		});
		if (human_wins) {
			const step = {}; step.tile = target; step.unit = scout; game.event('move_unit',step); f.process_events(); f.finish_unit_move(scout.id);
		}
		advance(f);
		test.assert(!game.get_player(b).is_alive());
		test.assert(game.victory.view().kind == (human_wins ? 'conquest' : 'defeat'));
		f.retire();
	}
});
register('Conquer stock actors, objective capture and deadline victory',() => {
	const f = test.natural_startup_fixture(48,48,'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['SPARTANS','GAIANS','HIVE','UNIVERSITY','MORGANITES','BELIEVERS','PEACEKEEPERS'],'Citizen');
	f.configure_declared_world(); scenario.prepare(game,'conquer'); f.process_events();
	f.with_write(() => { scenario.start(game,'conquer'); });
	const cities = []; const units = []; const home_ids = {};
	const counts = () => { const result = []; for (p of game.get_players()) {
		let cities = 0; let units = 0;
		for (city of game.bm.get_bases()) { if (city.get_owner().id == p.id) { cities++; } }
		for (u of game.um.get_units()) { if (u.owner == p.id) { units++; } }
		result :+ [p.get_faction().id,cities,units];
	} return result; };
	for (city of game.bm.get_bases()) {
		const tile = city.get_tile(); const production = city.get_production();
		cities :+ [city.name,city.get_owner().get_faction().id,tile.x,tile.y,city.get_size(),production.minerals];
		const key = #to_string(city.id); home_ids[key] = city.name;
	}
	for (unit of game.um.get_units()) {
		const tile = unit.get_tile(); const home = #to_string(unit.get_terraform_home());
		units :+ [unit.get_def().name,unit.get_owner().get_faction().id,tile.x,tile.y,home_ids[home]];
	}
	test.assert(#sizeof(cities) == 6 && #sizeof(units) == 9 && game.get_year() == 2169 && game.get_player().get_energy_state().credits == 91);
	#print('VICTORY_CHECK stock ' + #json_text_exact({cities:cities,units:units,counts:counts()}));
	f.enable_movement();
	const enter = (sx,sy,tx,ty) => {
		const target = game.tm.get_tile(tx,ty); const source = game.tm.get_tile(sx,sy);
		let rover = null;
		f.with_write(() => {
			// The clean checkpoint fixes the outcome, but not the original draws.
			// Exercise the real attack/casualty/entry policies with this resolved exchange.
			const row = {type:'UnityRover',morale:6,health:1.0}; row.owner = game.get_player(); row.tile = source;
			const create = {data:row,caller:0}; create.game = game;
			rover = #include('../default/game/event/spawn_unit').apply(create).unit;
			const defenders = target.get_units(); const defender = defenders[0];
			test.assert(rover.movement == 3.0 && defender.get_def().id == 'ScoutPatrol');
			const battle = {caller:0,data:{},resolved:{attacker_dead:false,defender_dead:true,sequence:[[false,0.3],[true,1.0]]}};
			battle.data.attacker = rover; battle.data.defender = defender;
			const clock = {show_animations:(animations) => { for (animation of animations) { animation.oncomplete(); } return 1; }};
			const services = {}; services.um = game.um; services.tm = game.tm; services.diplomacy = game.diplomacy; services.am = clock;
			services.event = (name,data) => {
				const child = {caller:0}; child.game = game; child.data = data;
				test.assert(name == 'despawn_unit'); #include('../default/game/event/despawn_unit').apply(child);
			};
			battle.game = services;
			#include('../default/game/event/attack_unit').apply(battle);
			test.assert(rover.get_tile() == source && #round(rover.health * 10.0) == 7 && rover.movement == 2.0);
			test.assert(target.get_base().get_production().choice_id == 'SCOUT_PATROL');

		});
		const step = {}; step.unit = rover; step.tile = target;
		game.event('move_unit',step); f.process_events(); f.finish_unit_move(rover.id);
		const arrived = game.um.get_unit(rover.id);
		test.assert(target.get_base().get_owner().id == game.get_player().id && arrived.health == 1.0 && arrived.movement == 1.0 && arrived.get_terraform_home() == 0);
	};
	enter(28,14,28,12); test.assert(game.get_player().get_energy_state().credits == 178); test.assert(game.victory.view().objectives == 2 && game.tm.get_tile(28,12).get_base().get_size() == 2);
	const remaining = game.tm.get_tile(23,13).get_base(); test.assert(remaining.get_production().choice_id == 'SCOUT_PATROL');
	game.event('review_scenario_capture',{turn:game.get_turn()}); f.process_events(); test.assert(remaining.get_production().choice_id == 'FORMERS');
	enter(24,12,23,13); test.assert(game.get_player().get_energy_state().credits == 178); test.assert(game.victory.view().objectives == 3 && !game.get_player(1).is_alive());
	#print('VICTORY_CHECK eradication ' + #json_text_exact({count:game.victory.view().objectives,counts:counts()}));
	test.assert(game.victory.view().kind == ''); advance(f);
	test.assert(game.victory.view().kind == 'scenario_victory' && game.get_year() == 2170);
	test.assert(game.tm.get_tile(5,19).get_base().get_production().choice_id == 'COLONY_POD');
	f.retire();
});
behavior.group_staged(cases);
