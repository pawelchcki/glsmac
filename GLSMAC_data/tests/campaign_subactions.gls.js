const behavior = #include('./_behavior');
const setup = #include('./_probe_field_fixture');
const service = #include('../default/game/probe_operations');
for (captured of [false,true]) {
	behavior.scenario('Untraceable capture consumes the team, success=' + #to_string(captured),() => {
		const f = setup(true,false); const game = f.game;
		f.act('field'); const r = f.act('covert',{captured:captured});
		test.assert(!game.um.has_unit(f.id) && game.um.get_unit(f.victim).owner == (captured ? 0 : 1));
		test.assert(game.get_player(0).get_energy_state().credits == 493 && game.get_relationship(1,0) == 0);
		test.assert(service.pending(game).stage == 'covert_result');
		f.undo(r);
		test.assert(game.um.has_unit(f.id) && game.um.get_unit(f.victim).owner == 1 && game.get_player(0).get_energy_state().credits == 500);
	});
}
behavior.scenario('Probe missions disrupt city output and faction research, with reversible effects',() => {
	const f = setup(false,false); const game = f.game;
	f.set_declared_research(1,[],(0-1),12);
	f.act('begin');
	const science = game.get_research_science(1); test.assert(science.accumulated == 12);
	const assassinate = f.act('assassinate');
	test.assert(game.get_research_science(1).accumulated == 0); f.undo(assassinate);
	test.assert(game.get_research_science(1) == science);
	const riot = f.act('riot'); test.assert(f.base.in_drone_riots());
	f.undo(riot); test.assert(!f.base.in_drone_riots()); f.act('riot');
	f.act('rioting',{survived:false}); f.act('close');
	f.set_declared_turn(2);
	f.with_write(() => { f.base.process_production(2,2); });
	test.assert(f.base.get_production().minerals == 5 && f.base.in_drone_riots());
	f.set_declared_turn(3);
	f.with_write(() => { f.base.process_production(3,2); });
	test.assert(f.base.get_production().minerals == 7 && !f.base.in_drone_riots());
});
behavior.scenario('The Hive collects annual loan installments after the negotiation has closed',() => {
	const f = #include('./_council_fixture')([],1,[1]); const game = f.game;
	f.declare_relationship(0,1,[14,0,0,7,0,(0-1)]); f.declare_relationship(1,0,[14,0,0,7,0,(0-1)]);
	f.with_write(() => { game.get_player(1).change_energy(240,10,1); });
	for (action of ['open','continue','proposal','loan','loan_payments','accept','end_call']) {
		const v = game.diplomacy.view(0);
		if (action == 'accept') { test.assert(v.loan == 83 && v.installment == 2); }
		game.event('diplomacy_action',{peer:1,action:action,revision:v.revision}); f.process_events();
		test.assert(game.diplomacy.view(0).revision == v.revision + 1,action);
	}
	test.assert(f.credits() == [94,167,10,110,10,10,10]);
	f.roundtrip_diplomacy();
	f.with_write(() => { game.advance_turn(2); });
	test.assert(f.credits() == [92,169,10,110,10,10,10]);
	f.roundtrip_diplomacy();
	f.with_write(() => { game.advance_turn(3); });
	test.assert(f.credits() == [90,171,10,110,10,10,10]);
	f.with_write(() => { game.get_player(0).change_energy(0-90,90,3); game.advance_turn(4); });
	test.assert(f.credits() == [0,171,10,110,10,10,10]);
	f.roundtrip_diplomacy();
	f.with_write(() => { game.get_player(0).change_energy(200,0,4); game.advance_turn(5); });
	test.assert(f.credits() == [198,173,10,110,10,10,10]);
	test.assert(game.diplomacy.annual_loan_balance(0) == 0-2 && game.diplomacy.annual_loan_balance(1) == 2);
	f.with_write(() => { for (let turn = 6; turn <= 102; turn++) { game.advance_turn(turn); } });
	test.assert(f.credits() == [4,367,10,110,10,10,10]);
	test.assert(game.diplomacy.annual_loan_balance(0) == 0 && game.diplomacy.annual_loan_balance(1) == 0);
	f.with_write(() => { game.advance_turn(103); });
	test.assert(f.credits() == [4,367,10,110,10,10,10]);
	f.retire();
});
behavior.scenario('Every custom checkbox survives rules transfer independently',() => {
	const source = test.production_fixture(); const target = test.production_fixture();
	const rules = source.game.get_settings().global.rules;
	const receiver = target.game.get_settings().global.rules;
	const custom = #include('../default/game/custom_rules');
	let bit = 1;
	for (row of custom.standard) {
		rules.set_custom_mask(bit); target.restore_rules_settings(source.rules_settings_snapshot('current'));
		test.assert(receiver.get_custom_mask() == bit && custom.mask(custom.values(receiver)) == bit);
		bit = bit * 2;
	}
});
behavior.scenario('Setup rules drive actual market eligibility',() => {
	const f = #include('./_council_fixture')([61],1,[]); const g = f.game; const rules = g.get_settings().global.rules;
	const custom = #include('../default/game/custom_rules');
	const previous = rules.get_custom_mask();
	test.assert(custom.mask(custom.values(rules)) == previous);
	f.with_write(() => { g.get_player(0).change_energy(989,11,1); });
	test.assert(g.victory.quote(0).available);
	f.with_write(() => { rules.set_custom_mask(previous - 8); });
	test.assert(!g.victory.quote(0).available);
	f.with_write(() => { rules.set_custom_mask(previous); });
	test.assert(g.victory.quote(0).available);
	f.retire();
});
behavior.scenario('Capital routes deliver a produced Scout and an active unit can remove a local improvement',() => {
	const f = #include('./_council_fixture')([],1,[]); const g = f.game;
	const home = f.capital; const owner = g.get_player(0); const tile = g.tm.get_tile(0,4); const created = {};
	const route = #include('../default/game/event/set_delivery_base'); const remove = #include('../default/game/event/destroy_enhancement');
	f.with_write(() => {
		const city = g.bm.spawn_base(owner,tile,{name:'Delivery',facilities:[]});
		const e = {caller:0,data:{base_id:home.id,destination:city.id,previous:0,turn:1}}; e.game = g;
		test.assert(!#is_defined(route.validate(e))); route.apply(e); test.assert(home.delivery_base() == city.id);
		route.rollback(e); test.assert(home.delivery_base() == 0); route.apply(e);
		const start = g.get('starting_unit_rules');
		owner.add_production_choice('SCOUT_PATROL',{type:'unit',id:start[2].id,cost:10,cost_rows:1,population_cost:0});
		home.restore_production({choice_id:'SCOUT_PATROL',minerals:0,last_processed_turn:0},'');
		home.process_production(1,10);
		const units = home.get_tile().get_units(); created.unit = units[0];
		const plan = created.unit.get_automation();
		test.assert(plan.command == 'move_to' && plan.target_x == 0 && plan.target_y == 4);
		const step = #include('../default/game/terraforming_automation').decision(g,created.unit,plan);
		test.assert(step.kind == 'move' && step.x == 0 && step.y == 4);
		const u = g.um.spawn_unit({def:'ScoutPatrol',owner:owner,tile:tile,morale:1,health:1.0}); u.movement = 1.0;
		const items = #clone(tile.terraforming); items.farm = true;
		g.tm.apply_terrain([{x:0,y:4,terraforming:items}],[]);
		const order = {caller:0,data:{unit_id:u.id,x:0,y:4,turn:1,improvement:'farm'}}; order.game = g;
		order.applied = remove.apply(order);
		test.assert(!g.tm.get_terraforming(0,4).farm,'farm removed');
		test.assert(g.um.get_unit(u.id).movement == 0.0,'destroy spends movement');
		remove.rollback(order);
		test.assert(g.tm.get_terraforming(0,4).farm,'farm restored');
		test.assert(g.um.get_unit(u.id).movement == 1.0,'undo restores movement');
	});
	f.retire();
});
behavior.scenario('Look First and Time Warp open with an unsettled faction and the configured survey',() => {
	const f = test.natural_startup_fixture(16,16,'flat-arid'); const g = f.game;
	#include('./_natural_startup_mechanics')(f); f.initialize_isolated_player('GAIANS','Citizen');
	const rules = g.get_settings().global.rules;
	rules.set_custom_mask(rules.get_custom_mask() + 64 + 16384 - 2048);
	f.start_world();
	test.assert(g.get_turn() == 1 && g.get('scenario_year_offset') == 50);
	test.assert(#sizeof(g.bm.get_bases()) == 0,'Look First starts without a settled capital');
	let pods = 0; let workers = 0;
	for (unit of g.um.get_units()) {
		if (unit.def == 'ColonyPod') { pods++; }
		if (unit.def == 'Formers') { workers++; }
	}
	test.assert(pods >= 2 && workers >= 1,'Time Warp grants an extra pod and Formers');
	let seen = 0;
	for (let y=0;y<16;y++) { for (let x=y%2;x<16;x=x+2) {
		if ((g.diplomacy.tile_mask(x,y)/2)%2 == 1) { seen++; }
	} }
	test.assert(seen == 128,'Unity survey reveals the map to the faction');
	f.retire();
});
behavior.scenario('Capital context orders open the live delivery chooser, landmark field and square information',() => {
	const f = #include('./_council_fixture')([],1,[]); const g = f.game;
	const home = f.capital; const tile = home.get_tile(); let second = 0;
	f.with_write(() => { second = g.bm.spawn_base(g.get_player(0),g.tm.get_tile(0,4),{name:'Recipient',facilities:[]}).id + 0; });
	const mocks = #include('./_ui_mocks'); const display = mocks.display();
	const events = mocks.events(); events.get_turn = g.get_turn; events.get_player = g.get_player;
	events.bm = g.bm; events.tm = g.tm; events.event = g.event;
	let selected = []; events.select_tile = (t) => { selected = [t.x + 0,t.y + 0]; };
	const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}}}; p.game = events; p.ui = display.ui; p.root = display.root;
	const popup = #include('../default/ui/parts/game/popup/popup'); p.modules.popup = popup;
	popup.available_popups = ['map_landmark','scenario_form','unit_logistics']; popup.no_sliding = true; popup.init(p);
	const open = #include('../default/ui/parts/game/menu/base_context_orders');
	open(p,'SET DELIVERY ROUTE',home);
	test.assert(popup.popup_defs.unit_logistics.choices == [{label:'No delivery route',value:0},{label:'Recipient',value:second}]);
	display.find('button','text','Recipient').emit('click',{}); display.find('button','text','OK').emit('click',{});
	f.process_events(); test.assert(home.delivery_base() == second);
	open(p,'NAME LANDMARK',home);
	const field = display.find('input','value',''); field.value = 'First Landing'; field.emit('input',{});
	f.process_events(); test.assert(g.tm.get_landmark(tile.x,tile.y) == 'First Landing');
	open(p,'INFO ON THIS SQUARE',home);
	test.assert(selected == [tile.x,tile.y] && #sizeof(popup.popup_defs.scenario_form.labels) > 1);
	display.root.remove(); f.retire();
});
