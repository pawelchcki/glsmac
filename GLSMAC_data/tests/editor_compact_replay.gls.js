const behavior = #include('./_behavior');
const emit = (route,point,data) => { #print('EDITOR_COMPACT ' + #json_text_exact([route,point,data])); };
const stock = #include('../default/game/world/stock_scenario');

behavior.scenario('Explore and Expand keeps the rover available as Sparta builds its opening Pod',() => {
	const f = test.natural_startup_fixture(48,48,'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['SPARTANS','GAIANS','HIVE','UNIVERSITY','MORGANITES','BELIEVERS','PEACEKEEPERS'],'Citizen');
	f.configure_declared_world(); stock.prepare(game,'explore'); f.process_events();
	f.with_write(() => { stock.start(game,'explore'); });
	const base = game.tm.get_tile(22,26).get_base();
	const rovers = game.um.get_units_of_type('ScenarioDesign320'); const rover = rovers[0];
	const view = #include('./_ui_mocks').display(); const popup = #include('../default/ui/parts/game/popup/popup');
	popup.available_popups = ['first_turn_warning']; popup.no_sliding = true;
	const params = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}}}; params.ui = view.ui; params.game = {};
	popup.init(params);
	const warning = () => { popup.show('first_turn_warning',(confirmed) => { if (confirmed) { game.event('complete_turn',{}); f.process_events(); } }); };
	const choice = (step) => {
		const yes = view.find('button','text','Yes, end the turn.');
		const no = view.find('button','text','Cancel.');
		emit('stock',step,{choices:[no.active,yes.active]});
	};
	const map = (step) => { emit('stock',step,{year:game.get_year(),credits:game.get_player().get_energy_state().credits}); };
	map('opening-map'); warning(); choice('decline-warning'); view.find('button','text','OK').emit('click',{}); map('cancel-preserves-opening');
	for (step of ['city-two-turns','city-one-turn','new-colony-pod-stationed']) {
		if (step != 'city-two-turns') {
			const first = step == 'city-one-turn'; const label = first ? 'first-turn' : 'second-turn';
			map(first ? 'city-closed-before-first-turn' : 'city-closed-before-second-turn');
			warning(); choice(label + '-warning'); view.find('button','text','Yes, end the turn.').emit('click',{});
			choice(label + '-yes'); view.find('button','text','OK').emit('click',{});
			map(first ? 'first-turn-advanced' : 'actual-colony-pod-built');
		}
		const project = base.get_production(); const queued = base.get_production_queue(); const net = game.get('f_base_get_pending_production')(base);
		let cost = 0; let name = ''; for (c of base.get_owner().get_production_choices()) { if (c.id == project.choice_id) { cost = c.cost; name = c.name; } }
		emit('stock',step,{year:game.get_year(),credits:game.get_player().get_energy_state().credits,project:#uppercase(name),minerals:project.minerals,
			estimate:net > 0 ? (cost-project.minerals+net-1)/net : 0,size:base.get_size(),stationed:#sizeof(base.get_tile().get_units()),waiting:#sizeof(queued)});
		test.assert(rover.movement == 2.0 && rover.get_tile().x == 24 && rover.get_tile().y == 24);
	}
	view.root.remove(); f.retire();
});

const control = (view,label) => {
	for (node of view.nodes) { if (node.kind == 'button' && node.is_visible() && #typeof(node.text) == 'String' && #uppercase(node.text) == #uppercase(label)) { return node; } }
	throw Error('Missing button: ' + label);
};
behavior.scenario('City editor toggles the facility immediately and refreshes the Resource tab on reopening',() => {
	const f = #include('./_base_operations_fixture')(); const screen = f.management; const base = f.base;
	f.native.with_write(() => { const project = base.get_production(); project.minerals = 12; base.restore_production(project,''); });
	f.menu.scenario_editor_enabled = () => { return true; }; f.events.is_master = f.game.is_master;
	const pp = screen.sections.buttons.p; const section = #include('../default/ui/parts/game/popup/base_screen/facilities');
	section.init(pp); screen.sections.facilities = section;
	let shown = null; screen.sections.resources.set = (data) => { shown = [data.nutrients.profit,data.minerals.profit,data.energy.profit]; };
	const open = () => { f.popup.set('base_screen',{base:base}); f.popup.show('base_screen'); };
	open(); const initial = #clone(shown);
	const read = (step) => {
		const names = []; for (b of section.list.children) { if (!b.removed) { names :+ #uppercase(b.text); } }
		const delta = []; for (let i = 0; i < 3; i++) { delta :+ (shown[i] - initial[i]); }
		emit('facilities',step,{facilities:names,intakes:delta,minerals:base.get_production().minerals});
	};
	const edit = () => { screen.sections.buttons.editor_button.emit('click',{}); control(f.view,'Edit Base Facilities').emit('click',{}); };
	const toggle = (present) => {
		const row = control(f.view,'Recycling Tanks  —  ' + (present ? 'Present' : 'Not Available'));
		row.emit('click',{}); control(f.view,'Toggle').emit('click',{}); f.flush();
		const refreshed = {}; refreshed.base = base; f.events.emit('update_base',refreshed);
		test.assert(base.has_facility('RECYCLING_TANKS') != present);
	};
	edit(); read('facilities-baseline'); toggle(false); read('recycling-toggled-on');
	control(f.view,'Done').emit('click',{}); read('install-editor-done');
	f.escape(); open(); read('installed-city-reopened'); edit(); read('installed-reread');
	toggle(true); read('recycling-toggled-off'); control(f.view,'Done').emit('click',{}); read('remove-editor-done');
	f.escape(); open(); read('removed-city-reopened'); edit(); read('removed-reread'); control(f.view,'Done').emit('click',{});
	read('restored-editor-done'); f.escape(); f.view.root.remove();
});

behavior.scenario('Changing Scout allegiance leaves the Formers support link and the Gaian base intact',() => {
	const f = test.natural_startup_fixture(16,16,'flat-arid'); const g = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'],'Citizen'); f.configure_declared_world();
	const tile = g.tm.get_tile(4,4); let base = null; let scout = null;
	f.with_write(() => {
		base = g.bm.spawn_base(g.get_player(0),tile,{name:'Gaia\'s Landing',facilities:['HEADQUARTERS']});
		base.create_pop({type:'DOCTOR'});
		scout = g.um.spawn_unit({def:'ScoutPatrol',owner:g.get_player(0),tile:tile,morale:0,health:1.0});
	});
	g.event('spawn_unit',{type:'Formers',owner:g.get_player(0),tile:tile,morale:2,health:1.0,home:base.id + 0,select:true}); f.process_events();
	const read = (point) => {
		const units = {}; const supported = [];
		for (u of tile.get_units()) { const key = #uppercase(u.get_def().name); units[key] = u.get_owner().get_faction().id + '';
			if (u.get_home_base_id() == base.id) { supported :+ key; } }
		emit('owner',point,{stationed:units,supported:supported});
		test.assert(base.get_owner().get_faction().id == 'GAIANS' && g.get_year() == 2101 && scout.movement == 1.0);
	};
	read('support-before-transfer');
	const view = #include('./_ui_mocks').display();
	const popup = #include('../default/ui/parts/game/popup/popup');
	const menu = {headers:[],scenario_editor_enabled:() => {return true;},close_all:() => {}}; menu.game = g; menu.selected_unit_id = scout.id + 0;
	const params = {modules:{bottom_bar:{height:256}}}; params.game = g; params.ui = view.ui;
	params.modules.menu = menu; params.modules.popup = popup;
	popup.available_popups = ['unit_logistics','scenario_form']; popup.no_sliding = true; popup.init(params);
	#include('../default/ui/parts/game/menu/unit_logistics')(menu,params);
	const picker = popup.popup_defs.unit_logistics; const form = popup.popup_defs.scenario_form;
	const click = (body,text) => { for (b of body.children) { if (b.kind == 'button' && b.text == text) { b.emit('click',{}); return; } } throw Error('Missing ' + text); };
	const read_picker = (id) => {
		const owners = [];
		for (choice of picker.choices) { owners :+ (g.um.get_unit(choice.value).get_owner().get_faction().id + ''); }
		emit('owner',id,{selected:picker.selected,owners:owners,title:#uppercase(picker.title.text)});
	};
	const owner_row = (id) => {
		const names = []; for (name of form.labels) { names :+ #uppercase(name); }
		emit('owner',id,{selected:form.selected,labels:names});
	};
	for (step of [['gaian-owner-current','Hive','hive-owner-focused','support-during-transfer'],['hive-owner-reread','Gaians','gaian-owner-focused','support-after-restoration']]) {
		menu.unit_logistics('edit_unit_home');
		if (menu.selected_unit_id == null) {
			read_picker('view-mode-unit-picker'); click(picker.body,'Scout Patrol'); read_picker('foreign-scout-picker-focus');
			click(picker.body,'OK');
		}
		click(picker.body,'Player'); owner_row(step[0]); click(form.body,step[1]); owner_row(step[2]);
		click(form.body,'OK'); f.process_events(); read(step[3]);
		menu.selected_unit_id = null; menu.selected_tile = tile;
	}
	view.root.remove();
	f.retire();
});
