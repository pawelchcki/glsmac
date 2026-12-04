// Drive the shipped popup, Workshop and HUD controls with a display-free UI.
// Capture logical registrations at settled checkpoints.
const mocks = #include('./_ui_mocks');
const emit = (registry,route,step,roots,details) => {
	const current = {};
	for (root of roots) { current[root] = registry.snapshot(root); }
	#print('WIDGET_REGISTRY ' + #json_text_exact({route:route,step:step,trees:current,status:registry.status(),details:details}));
};
const environment = (popup,game,second) => {
	const view = mocks.display();
	view.ui.get_width = () => { return 1024; }; view.ui.get_height = () => { return 768; };
	const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}},glsmac:{}};
	p.game = #is_defined(game) ? game : mocks.events(); p.ui = view.ui; p.root = view.root; p.el = view.root;
	const manager = #include('../default/ui/parts/game/popup/popup');
	manager.available_popups = [popup]; if (#is_defined(second)) { manager.available_popups :+ second; } manager.no_sliding = true; manager.init(p);
	p.modules.popup = manager;
	const f = {}; f.p = p; f.view = view; f.manager = manager;
	f.click = (label) => { view.find('button','text',label).emit('click',{}); };
	return f;
};
const preferences = () => {
	const f = environment('preferences');
	for (step of ['initial','open','close','reopen','close-again']) {
		if (step == 'open' || step == 'reopen') { f.p.modules.preferences.open('audio'); }
		if (step == 'close' || step == 'close-again') { f.manager.popup.el.emit('keydown',{code:'ESCAPE',modifiers:{}}); }
		emit(f.p.modules.widget_registry,'preferences',step,['preferences'],null);
	}
	f.view.root.remove();
};
preferences();
const upper_map = () => {
	const source = #include('./_design_workshop_ui_fixture')('Ecology');
	const f = environment('preferences',source.game,'base_operations');
	const p = f.p;
	p.game.is_started = () => { return true; }; p.game.is_turn_complete = (id) => { return false; };
	p.modules.menu.menus = {left_menu:{}}; p.modules.menu.menus.left_menu.el = f.view.root;
	const escape = (el) => { el.emit('keydown',{code:'ESCAPE',modifiers:{}}); };
	for (step of ['initial','preferences-open','preferences-closed','workshop-open','workshop-closed','base-operations-open','base-operations-closed']) {
		if (step == 'preferences-open') { p.modules.preferences.open('audio'); }
		if (step == 'preferences-closed') { escape(f.manager.popup.el); }
		if (step == 'workshop-open') {
			p.modules.workshop = #include('../default/ui/parts/game/workshop/workshop'); p.modules.workshop.init(p);
			test.assert(p.modules.workshop.open()); f.click('CONTINUE');
		}
		if (step == 'workshop-closed') {
			escape(f.view.find('window','width',1024));
		}
		if (step == 'base-operations-open') { f.manager.show('base_operations'); }
		if (step == 'base-operations-closed') { escape(f.manager.popup.el); }
		emit(p.modules.widget_registry,'map',step,['map'],null);
	}
	f.view.root.remove(); source.view.root.remove();
};
upper_map();
const minimap = () => {
	const f = environment('turn_confirmation');
	f.p.game.get_year = () => { return 2101; };
	f.p.game.get_player = () => { return {id:0,get_energy_state:() => { return {credits:11}; }}; };
	#include('../default/ui/parts/game/bottom_bar/mini_map').init(f.p);
	for (row of [['initial-world-map',null],['show-detail-map','Detail Map'],['show-world-map','World Map']]) {
		if (row[1] != null) { f.click(row[1]); }
		emit(f.p.modules.widget_registry,'lower-hud',row[0],['lower-hud'],null);
	}
	f.view.root.remove();
};
minimap();
const guard = (world) => {
	const native = world.game; const tm = native.tm;
	return world.world_view() + {map:{width:tm.get_map_width(),height:tm.get_map_height()},turn:native.get_turn()};
};
const city = (world) => {
	const f = environment('base_screen',world.game);
	const screen = f.manager.popup_defs.base_screen;
	const base = world.game.tm.get_tile(19,67).get_base();
	const owner = base.get_owner();
	world.with_write(() => {
		base.rename(owner.id,world.game.get_turn(),base.name,'Gaia\'s Landing');
		owner.add_production_choice('FORMERS',{type:'unit',id:'Formers',cost:20,cost_rows:2,population_cost:0});
		base.restore_production({choice_id:'FORMERS',minerals:9,last_processed_turn:0},'');
	});
	for (step of ['start-map','city-open','picker-open','picker-canceled','city-closed']) {
		if (step == 'city-open') { f.manager.set('base_screen',{base:base}); f.manager.show('base_screen'); }
		if (step == 'picker-open') { screen.show_production_selection(); }
		if (step == 'picker-canceled') { screen.production_selection.emit('keydown',{code:'ESCAPE',modifiers:{}}); }
		if (step == 'city-closed') { f.manager.popup.el.emit('keydown',{code:'ESCAPE',modifiers:{}}); }
		emit(f.p.modules.widget_registry,'base-window',step,['city'],{name:base.name,project:base.get_production().choice_id,
			queue_size:#sizeof(base.get_production_queue()),world:guard(world)});
	}
	f.view.root.remove();
};
const social = () => {
	const natural = test.natural_startup_fixture(16,16,'flat-arid');
	const sources = #include('./_natural_first_city_sources_fixture')({text_profile:''});
	const lines = #split(sources.sources['gaians.txt'],'\n');
	const pairs = #split(lines[2],','); pairs[1] = 'DocLoy';
	let bonuses = '';
	for (field of pairs) { if (bonuses != '') { bonuses += ','; } bonuses += field; }
	lines[2] = bonuses + ',ENERGY,100';
	let text = ''; for (line of lines) { text += line + '\n'; }
	sources.sources['gaians.txt'] = text; sources.reload();
	#include('./_natural_startup_mechanics')(natural,sources);
	natural.initialize_single_player('GAIANS','Citizen'); natural.start_world();
	const game = natural.game;
	game.set('technology_rules',[{id:43,name:'Doctrine: Loyalty'}]);
	natural.with_write(() => { game.technologies.set(43,[(0 - 1),(0 - 1)],2,[0,0,0,0]); });
	const f = environment('social_engineering');
	f.p.game.get_player = () => { return game.get_player(); };
	f.p.game.get_turn = () => { return game.get_turn(); };
	f.p.game.is_started = game.is_started; f.p.game.is_turn_complete = game.is_turn_complete;
	const panel = f.manager.popup_defs.social_engineering;
	for (step of ['initial','open','choose-police-state','cancel','reopen']) {
		if (step == 'open' || step == 'reopen') {
			test.assert(panel.open());
			if (panel.tour) { f.view.find('button','id','social-continue').emit('click',{}); }
		}
		if (step == 'choose-police-state') { f.view.find('button','id','social-model-0-1').emit('click',{}); }
		if (step == 'cancel') { f.view.find('button','id','social-cancel').emit('click',{}); }
		let draft = null;
		let locks = [false,false,false];
		if (#is_defined(panel.session)) { locks = panel.session.locks; }
		if (f.manager.is_shown()) {
			const models = panel.draft.models; const preview = game.get_player().preview_social_models(models);
			draft = {models:models,ratings:preview.ratings};
		}
		emit(f.p.modules.widget_registry,'social-engineering',step,['social-engineering','lower-hud'],{draft:draft,locks:locks});
	}
	f.view.root.remove(); natural.retire();
};
social();
const links = (world) => {
	const f = environment('datalinks',world.game);
	const empty = 0 - 1;
	// Only the two navigated technologies and their immediate edges enter this
	// bounded catalog. The stock article inventory is a separate observation.
	const technology = (id,name,left,right) => { return {id:id,name:name,prerequisites:[left,right]}; };
	const techs = [
		technology(80,'Adaptive Doctrine',1,2),technology(81,'Adaptive Economics',3,4),
		technology(1,'First Doctrine Prerequisite',empty,empty),technology(2,'Second Doctrine Prerequisite',empty,empty),
		technology(3,'First Economics Prerequisite',empty,empty),technology(4,'Second Economics Prerequisite',empty,empty),
		technology(5,'Later Doctrine',80,empty),technology(6,'Later Economics',81,empty),
	];
	const library = #include('../default/game/datalinks').catalog({ids:() => { return []; }},techs,world.game.get_players());
	for (step of ['first-city-map','datalinks-open','technologies','adaptive-economics','back-to-doctrine','back-to-zone','datalinks-closed']) {
		if (step == 'datalinks-open') { f.manager.set('datalinks',{library:library}); f.manager.show('datalinks'); }
		if (step == 'technologies') { f.click('TECH ADVANCES'); }
		if (step == 'adaptive-economics') { f.click('Adaptive Economics'); }
		if (step == 'back-to-doctrine' || step == 'back-to-zone') { f.click('BACK'); }
		if (step == 'datalinks-closed') { f.click('EXIT'); }
		let dialog = {visible:false};
		if (f.manager.is_shown()) {
			const v = f.manager.popup_defs.datalinks.view;
			dialog = {visible:true,article:v.article % 10000,category:v.category,history:v.history,visible_rows:v.slots};
		}
		emit(f.p.modules.widget_registry,'datalinks',step,['datalinks','lower-hud'],dialog + {world:guard(world)});
	}
	f.view.root.remove();
};
// Both panels operate on the very same initialized seven-player map.
const world = #include('./_media_map_fixture')();
city(world); links(world); world.retire();
