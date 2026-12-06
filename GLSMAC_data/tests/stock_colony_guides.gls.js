const behavior = #include('./_behavior');
const mocks = #include('./_ui_mocks');
behavior.scenario('Explore Colony Pod selection, tutorial suppression and spent founding order',() => {
	const f = test.natural_startup_fixture(48,48,'flat-arid');
	const game = f.game;
	f.declare_stock_scenario('explore');
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['SPARTANS','GAIANS','HIVE','UNIVERSITY','MORGANITES','BELIEVERS','PEACEKEEPERS'],'Citizen');
	f.configure_declared_world();
	const scenario = #include('../default/game/world/stock_scenario');
	scenario.prepare(game,'explore'); f.process_events();
	const components = test.parse_smac_text(#include('./_startup_unit_rules_fixture').source,'rules');
	game.set('workshop_rules',{chassis:components.rows('CHASSIS'),weapon:components.rows('WEAPONS'),
		armor:components.rows('DEFENSES'),reactor:components.rows('REACTORS')});
	f.with_write(() => {
		for (player of game.get_players()) { #include('../default/game/workshop').initialize(game,player); }
		scenario.start(game,'explore');
	});
	const city = game.tm.get_tile(22,26).get_base(); const sparta = game.get_player();
	const rovers = game.um.get_units_of_type('ScenarioDesign320'); const rover = rovers[0];
	// The recordings begin after two upkeep passes. Supply the production
	// boundary because this fixture has no stock map food or mineral grid.
	game.event('complete_turn',{}); f.process_events();
	test.assert(game.get_year() == 2113 && sparta.get_energy_state().credits == 121);
	f.with_write(() => {
		while (city.get_size() < 2) { city.create_pop({type:'DOCTOR'}); }
		city.set('accumulated_nutrients',6);
		for (choice of sparta.get_production_choices()) {
			const production = city.get_production();
			if (choice.id == production.choice_id) {
				production.minerals = choice.cost;
				city.restore_production(production,'');
				break;
			}
		}
	});
	game.event('complete_turn',{}); f.process_events();
	test.assert(game.get_year() == 2114 && sparta.get_energy_state().credits == 122);
	const pods = game.um.get_units_of_type('ColonyPod');
	test.assert(#sizeof(pods) == 1 && pods[0].get_production_home() == city.id,'Pod built in Sparta Command');
	const pod = pods[0]; f.enable_movement();
	const view = mocks.display(); const events = mocks.events(); const map = mocks.events();
	view.ui.get_width = () => { return 1024; };
	for (key of ['get','get_um','get_bm','get_tm','get_year','get_turn','get_player','get_players','get_settings',
		'get_stock_scenario','is_started','is_turn_complete','message','validate_found_base','validate_found_base_unit','validate_join_base']) {
		events[key] = game[key];
	}
	const p = {modules:{popup:{is_shown:() => { return false; }}}};
	p.game = events; p.map = map; p.el = view.root; p.ui = view.ui;
	p.get_stats_str = #include('../default/ui/parts/game/bottom_bar/unit_stats');
	const preview = #include('../default/ui/parts/game/bottom_bar/object_preview'); preview.init(p);
	const terrain = #include('../default/ui/parts/game/bottom_bar/tile_preview'); terrain.init(p);
	let message = '';
	game.on('message',(e) => { message = e.text; });
	const select = (id) => {
		const unit = game.um.get_unit(id);
		f.selection_focus(id);
		const selection = {}; selection.unit = unit;
		events.emit('unit_select',selection); map.emit('unit_preview',selection);
		const location = {}; location.tile = unit.get_tile(); map.emit('tile_preview',location);
	};
	const wait = () => { select(f.selection_next(true)); };
	const click = (label) => { test.assert(view.find('button','text',label).emit('click',{})); };
	const upper_lines = (node) => {
		const result = [];
		for (line of node.children) { if (line.kind == 'text') { result :+ #uppercase(line.text); } }
		return result;
	};
	const sample = (id) => {
		const windows = view.live('window'); test.assert(#sizeof(windows) <= 1);
		let guide = null;
		if (#sizeof(windows) == 1) {
			const win = windows[0]; const top = view.ui.get_height() - win.bottom - win.height;
			const rect = (node) => { return [win.left+node.left,top+node.top,win.left+node.left+node.width,top+node.top+node.height]; };
			guide = {buttons:[]};
			for (child of win.children) {
				if (child.kind == 'button') { guide.buttons :+ [child.text,rect(child)]; }
				if (child.kind == 'panel') { guide.lines = upper_lines(child); guide.frame = rect(child); }
				if (child.kind == 'surface') { guide.illustration = rect(child); }
			}
		}
		#print('POD_GUIDE ' + #json_text_exact({id:id,guide:guide,unit:upper_lines(preview.lines),terrain:upper_lines(terrain.lines),
			tile:terrain.bottom_line.text,year:game.get_year(),credits:sparta.get_energy_state().credits,notice:#uppercase(message),
			pod:[pod.get_tile().x,pod.get_tile().y],city:city.name,project:city.get_production().choice_id,governor:city.get_governor().flags >= 128}));
	};
	select(rover.id); sample('ready-rover');
	wait(); sample('first-guide'); click('CLOSE'); sample('closed-guide');
	test.assert(#sizeof(view.live('window')) == 0 && preview.selected_unit_id == pod.id);
	wait(); sample('rover-after-close'); wait(); sample('guide-reopened');
	click('DON\'T SHOW AGAIN'); sample('disabled-guide'); wait(); sample('rover-after-disable');
	test.assert(preview.selected_unit_id == rover.id);
	wait(); sample('pod-reselected-guide-suppressed'); sample('ready-pod');
	test.assert(#sizeof(view.live('window')) == 0 && preview.selected_unit_id == pod.id);
	const destination = game.tm.get_tile(pod.get_tile().x - 2,pod.get_tile().y);
	const args = {}; args.unit = pod; args.tile = destination; game.event('move_unit',args); f.process_events();
	f.finish_unit_move(pod.id); f.process_events();
	test.assert(pod.get_tile() == destination && pod.movement == 0.0);
	select(f.selection_next(false)); sample('west-movement-selects-rover');
	select(pod.id); sample('nutrient-resource-guide'); click('CLOSE'); sample('west-pod-already-moved');
	test.assert(preview.frame.emit('keydown',{code:'B',modifiers:{}})); f.process_events(); sample('same-turn-build-refused');
	test.assert(preview.founding.dialog == null && destination.get_base() == null && game.um.has_unit(pod.id));
	view.root.remove(); f.retire();
});
