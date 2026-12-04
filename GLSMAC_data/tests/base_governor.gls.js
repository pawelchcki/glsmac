const behavior = #include('./_behavior');
// Release each mounted city fixture at the native collection boundary.
const cases = [];
const scenario = (name,run) => { cases :+ {name:name,run:run}; };
const fixture = #include('./_base_operations_fixture');
const model = #include('../default/game/base_governor');
const handler = #include('../default/game/event/set_base_governor');
scenario('City governor controls retain their per-base flags and switch the live project', () => {
	const f = fixture();
	const start = f.base.get_production();
	f.native.with_write(() => { f.base.restore_production({choice_id: 'FORMERS', minerals: 9, last_processed_turn: start.last_processed_turn}, ''); });
	const strip = #include('../default/ui/parts/game/popup/base_screen/top_buttons');
	const parameters = {}; parameters.body = f.view.root; parameters.ui = f.view.ui; parameters.game = f.events;
	strip.init(parameters); strip.set(f.base);
	const treasury = f.game.get_player().get_energy_state().credits;
	const sample = (id) => {
		const state = f.base.get_production(); const gov = f.base.get_governor();
		#print('GOVERNOR_SAMPLE ' + id + ' ' + #to_string(gov.flags) + ' ' + state.choice_id + ' ' +
			#to_string(state.minerals) + ' ' + #to_string(#sizeof(f.base.get_production_queue())));
	};
	sample('start-map'); sample('city-open');
	for (step of [[2,'main-off',64,'FORMERS'],[2,'main-on',128,'FORMERS'],[0,'select-explore',129,'COLONY_POD'],
		[1,'select-discover',130,'FORMERS'],[3,'select-build',132,'FORMERS'],[4,'select-conquer',136,'SCOUT_PATROL'],
		[2,'disable-conquer',8,'SCOUT_PATROL']]) {
		strip.controls[step[0]].emit('click', {}); f.flush(); strip.set(f.base);
		test.assert(f.base.get_governor().flags == step[2], step[1] + ' flags');
		test.assert(f.base.get_production().choice_id == step[3], step[1] + ' production');
		test.assert(f.base.get_production().minerals == 9 && f.game.get_player().get_energy_state().credits == treasury);
		sample(step[1]);
	}
	sample('return-map');
	f.view.root.remove();
});
scenario('Advanced settings edit a draft then submit selected bases with stale request protection', () => {
	const f = fixture(); f.open_menu(); f.report.all.emit('click', {}); f.report.advanced.emit('click', {});
	test.assert(#sizeof(f.report.settings.rows) == 19 && f.report.settings.rows[15].active);
	f.report.settings.rows[15].emit('click', {}); f.report.settings.cancel.emit('click', {});
	test.assert(f.report.settings == null && f.base.get_governor().options == 262137);
	f.report.advanced.emit('click', {}); f.report.settings.rows[15].emit('click', {}); f.report.settings.ok.emit('click', {}); f.flush();
	test.assert(f.base.get_governor().options == 229369 && f.base.get_production().choice_id == 'FORMERS');
	const event = {caller: f.game.get_player().id}; event.game = f.game;
	event.data = {turn: f.game.get_turn(), bases: [model.snapshot(f.base)], action: 'objective', value: 1};
	test.assert(!#is_defined(handler.validate(event)));
	f.native.with_write(() => { event.applied = handler.apply(event); });
	test.assert(f.base.get_production().choice_id == 'SCOUT_PATROL' && f.base.get_governor().flags == 129);
	test.assert(#is_defined(handler.validate(event)), 'Old selection must be rejected');
	f.native.with_write(() => { handler.rollback(event); });
	test.assert(f.base.get_production().choice_id == 'FORMERS' && f.base.get_governor().options == 229369);
	f.report.tabs[1].emit('click', {}); test.assert(f.report.tabs[1].active && f.row().detail.text != '');
	f.report.tabs[2].emit('click', {}); test.assert(f.report.tabs[2].active);
	f.escape(); f.view.root.remove();
});
scenario('Advanced Settings can switch a single city off and then apply to both owned cities', () => {
	const f = fixture(); let site = null;
	for (tile of f.base.get_tile().get_surrounding_tiles()) {
		if (site == null && tile.get_base() == null && !tile.is_water) { site = tile; }
	}
	let grove = null;
	f.native.with_write(() => {
		grove = f.game.bm.spawn_base(f.game.get_player(), site, {name:'Test Grove', facilities:[]});
		grove.create_pop({type:'DOCTOR'}); grove.select_production('SCOUT_PATROL');
	});
	f.open_menu(); test.assert(#sizeof(f.report.rows) == 2);
	const states = (capital, second) => {
		test.assert(model.enabled(f.base.get_governor().options, 0) == capital && model.enabled(grove.get_governor().options, 0) == second);
		test.assert(f.base.get_production().choice_id == 'FORMERS' && grove.get_production().choice_id == 'SCOUT_PATROL');
	};
	const apply = (checked) => {
		f.report.advanced.emit('click',{}); test.assert(f.report.settings.rows[0].active == checked);
		f.report.settings.rows[0].emit('click',{}); f.report.settings.ok.emit('click',{}); f.flush(); f.controller.refresh();
	};
	for (row of f.report.rows) { if (row.id == grove.id) { row.el.emit('click',{}); } }
	apply(true); states(true,false);
	f.report.all.emit('click',{}); apply(true); states(false,false);
	apply(false); states(true,true);
	f.escape(); f.view.root.remove();
});
const completion = (active) => {
	scenario('Conquer Scout completion chooses the next empty-queue item with Governor ' + #to_string(active), () => {
		const f = fixture(); const city = f.base;
		f.game.get_settings().global.rules.set_classic_governors(true);
		f.game.get_settings().global.map.preset_level = 2;
		const before = #sizeof(city.get_tile().get_units());
		const completed = {caller:0,data:{turn_id:2,minerals:1}}; completed.data.base = city; completed.game = f.game;
		f.native.with_write(() => {
			city.set_governor(city.get_owner().id,1,active ? 136 : 8,active ? 262137 : 262136);
			city.restore_production({choice_id:'SCOUT_PATROL', minerals:11, last_processed_turn:1},'');
			f.game.advance_turn(2);
			completed.applied = #include('../default/game/event/process_base_production').apply(completed);
		});
		test.assert(completed.applied.notice.governor == active && completed.applied.notice.city_item == 'SCOUT_PATROL');
		const state = city.get_production(); const next = active ? 'COLONY_POD' : 'SCOUT_PATROL';
		test.assert(state.choice_id == next && state.minerals > 0 && city.get_production_queue() == []);
		test.assert(#sizeof(city.get_tile().get_units()) == before + 1);
		let price = 0; for (choice of city.get_production_choices(true)) { if (choice.id == next) { price = choice.cost + 0; } }
		test.assert(price == (active ? 30 : 10));
		#print('GOVERNOR_COMPLETED ' + (active ? 'on' : 'off') + ' ' + next + ' ' + #to_string(price));
		f.view.root.remove();
	});
};
completion(true); completion(false);
behavior.group_staged(cases);
