const behavior = #include('./_behavior');
const mocks = #include('./_ui_mocks');
const emit = (name,data) => { #print('SCREEN_LAYOUT ' + name + ' ' + #json_text_exact(data)); };
const rect = (node,x,y) => {
	const left = x + node.left; const top = y + node.top;
	return [left,top,left + node.width,top + node.height];
};
const display = (width) => {
	const view = mocks.display();
	view.ui.get_width = () => { return width; }; view.ui.get_height = () => { return width == 800 ? 600 : 768; };
	return view;
};
const prefs = (width,page) => {
	const view = display(width); const state = {blink:false};
	const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}},game:{},glsmac:{}};
	p.ui = view.ui;
	p.glsmac.map_display_preferences = (names,blink,edge,production) => { state.blink = blink; };
	const manager = #include('../default/ui/parts/game/popup/popup');
	manager.available_popups = ['preferences']; manager.no_sliding = true; manager.init(p);
	const panel = manager.popup_defs.preferences;
	const capture = (step) => {
		const window = manager.popups.preferences.el; const controls = {}; const sliders = {};
		const x = window.left + panel.body.left; const y = window.top + panel.body.top;
		let i = 0;
		for (node of panel.body.children) {
			if (!node.removed && node.kind == 'button' && node.text != '' && node.text != 'X') {
				controls[node.text] = rect(node,x,y);
			}
			if (!node.removed && node.kind == 'scrollbar') {
				const channels = ['MAIN','VOICE','SFX','MUSIC']; const channel = channels[i];
				sliders[channel] = {bounds:rect(node,x,y),value:#round(node.value)}; i++;
			}
		}
		emit(page + '-' + #to_string(width) + '-' + step,{buttons:controls,sliders:sliders,checked:panel.draft,
			window:[x,y,x + window.width,y + window.height],blink:state.blink});
	};
	const click = (label) => { view.find('button','text',label).emit('click',{}); };
	const label = page == 'audio' ? 'WHOLE UNIT BLINKS.' : 'TUTORIAL MESSAGES.';
	const closed = (phase) => {
		emit(page + '-' + #to_string(width) + '-' + phase,{shown:manager.is_shown(),blink:state.blink});
	};
	closed('before'); p.modules.preferences.open(page); capture('initial');
	click(label); capture('draft'); click('CANCEL'); closed('cancel'); p.modules.preferences.open(page); capture('canceled');
	click(label); click('OK'); closed('apply'); p.modules.preferences.open(page); capture('applied');
	click(label); capture('restore-draft'); click('OK'); closed('restore'); p.modules.preferences.open(page); capture('restored');
	test.assert(panel.draft[label] == (page == 'game')); manager.popup.el.emit('keydown',{code:'ESCAPE',modifiers:{}}); closed('close'); view.root.remove();
};
const production = (width,queued) => {
	const view = display(width);
	const compact = width == 800;
	const classic = compact && !queued;
	const owner = {id:1}; const active = classic ? 'SCOUT_PATROL' : 'FORMERS'; const state = {waiting:[],selected:(0 - 1)};
	const p = {game:{},glsmac:{config:{}}}; p.ui = view.ui;
	p.glsmac.config['ui-edition'] = classic ? 'classic' : 'crossfire';
	p.game.get_player = () => { return owner; }; p.game.get_turn = () => { return 1; };
	const rules = #include('./_startup_unit_rules_fixture').parse().definitions;
	p.game.get = (name) => {
		if (name == 'starting_unit_rules') { return rules; }
		if (name == 'f_base_get_pending_production') { return (base) => { return 1; }; }
		return [];
	};
	const base = {get_governor:() => { return {}; },get_owner:() => { return owner; },
		get_production:() => { return {choice_id:active,minerals:9}; },get_production_queue:() => { return state.waiting; },has_facility:(id) => { return false; }};
	p.game.event = (name,data) => { state.waiting = #clone(data.queue); };
	const offers = [];
	const labels = classic ? [['SCOUT_PATROL','Scout Patrol'],['COLONY_POD','Colony Pod'],['RELOCATE','(Relocate)'],['TANKS','Recycling Tanks'],['NODE','Network Node'],['COMMAND','Command Center'],['STOCKPILE_ENERGY','Stockpile Energy']] :
		[['SCOUT_PATROL','Scout Patrol'],['COLONY_POD','Colony Pod'],['FORMERS','Formers'],['STOCKPILE_ENERGY','Stockpile Energy'],['WEATHER_PARADIGM','The Weather Paradigm']];
	// The fixture supplies the stock mineral row costs, unit component
	// declarations, and one mineral per turn. The picker calculates its ETA.
	const costs = {SCOUT_PATROL:8,COLONY_POD:24,FORMERS:16,WEATHER_PARADIGM:160};
	for (pair of labels) {
		const id = pair[0] + ''; let unit = '';
		for (rule of rules) { if (rule.choice == id) { unit = rule.id + ''; } }
		offers :+ {id:id,name:pair[1] + '',cost:#is_defined(costs[id]) ? costs[id] : 0,
			type:unit != '' ? 'unit' : (id == 'STOCKPILE_ENERGY' ? 'stockpile' : 'facility'),unit_id:unit,facility_id:id};
	}
	const key = (frame,code) => { frame.emit('keydown',{code:code,modifiers:{}}); };
	const click = (label) => { view.find('button','text',label).emit('click',{}); };
	let frame = null;
	const open = (slot) => {
		if (queued) {
			#include('../default/ui/parts/game/popup/base_screen/queue')(p,base,offers,() => { return true; },() => {},slot,(row) => { state.selected = row; });
			const windows = view.live('window'); frame = windows[0];
		} else {
			const screen = {}; screen.p = p; screen.base = base;
			screen.hide_production_selection = () => { frame.remove(); };
			#include('../default/ui/parts/game/popup/base_screen/production_grid').choose(screen,offers);
			frame = screen.production_selection;
		}
	};
	const capture = (step) => {
		const cards = []; const buttons = {}; const details = []; let focus = (0 - 1);
		const x = frame.align == 'top center' ? (width - frame.width) / 2 : frame.left;
		for (b of view.live('button')) {
			if (b.height == 105) {
				if (b.active) { focus = #sizeof(cards); }
				cards :+ {bounds:rect(b,x,frame.top),label:b.text};
			} else { buttons[b.text] = rect(b,x,frame.top); }
		}
		for (t of view.live('text')) { if (t.font == 'arialnb.ttf:10') { details :+ t.text; } }
		const outline = view.find('panel','id','production-card-focus');
		test.assert(#sizeof(cards) == (compact ? 15 : 20) && focus >= 0);
		emit((queued ? 'queue-' : 'choose-') + #to_string(width) + '-' + step,{cards:cards,buttons:buttons,focus:focus,
			row:state.selected,waiting:state.waiting,details:details,outline:rect(outline,x,frame.top)});
	};
	const closed = (step) => {
		emit((queued ? 'queue-' : 'choose-') + #to_string(width) + '-' + step,{shown:#sizeof(view.live('window')) > 0,waiting:state.waiting,row:state.selected});
	};
	closed('before'); open(null); capture('open');
	if (queued) {
		key(frame,'LEFT'); capture('scout');
		if (!compact) {
			click('INSERT'); capture('insert-scout'); click('COLONY POD'); capture('pod'); click('INSERT'); capture('insert-pod');
			click('OK'); closed('accept-insertions'); open(0); capture('reopen'); click('DELETE'); capture('delete');
		}
		if (compact) { click('CANCEL'); closed('cancel'); } else { click('OK'); closed('accept-deletion'); }
	} else {
		key(frame,'RIGHT'); capture('right');
		if (!compact) {
			key(frame,'TAB'); capture('tab'); key(frame,'PAGEDOWN'); capture('page-down');
			click('SCOUT PATROL'); capture('scout');
		}
		click('CANCEL'); closed('cancel');
		if (!compact) { open(null); capture('reopen'); key(frame,'ESCAPE'); closed('escape'); }
	}
	view.root.remove();
};
const reports = () => {
	const v = display(800); const p = {glsmac:{config:{}}}; p.ui = v.ui;
	p.glsmac.config['ui-edition'] = 'classic';
	const popup = {popup_def:{kind:1}};
	const hq = #include('../default/ui/parts/game/headquarters')(p,popup);
	for (name of ['laboratories','headquarters']) {
		hq.show(name);
		const live = v.live('panel'); const bar = live[0]; const icons = []; const selected = [];
		for (button of bar.children) { icons :+ rect(button,bar.left,600 - bar.bottom - bar.height); selected :+ button.active; }
		test.assert(#sizeof(icons) == 7); emit(name,{icons:icons,selected:selected}); hq.close();
	}
	const panes = #include('../default/ui/parts/game/report_panes')(p,'');
	const live = v.live('panel'); const host = live[3]; const footer = {};
	for (pair of [['DATALINKS',0],['CLOSE',248]]) {
		const b = panes.action(pair[0],pair[1],() => {}); footer[pair[0]] = rect(b,host.left,600-host.height-host.bottom);
	}
	emit('report-footer',footer); panes.close(); v.root.remove();
};
const locator = () => {
	const view = display(1024);
	const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}},glsmac:{},game:{}}; p.ui = view.ui;
	const mgr = #include('../default/ui/parts/game/popup/popup'); mgr.available_popups = ['base_locator']; mgr.no_sliding = true; mgr.init(p);
	mgr.set('base_locator',[{id:0,name:'Gaia\'s Landing',distance:0,size:1,rank:0}]); mgr.show('base_locator');
	const panel = mgr.popup_defs.base_locator; const frame = mgr.popups.base_locator.el;
	const x = (1024 - frame.width) / 2 + 3; const y = frame.top + panel.body.top;
	const controls = {};
	for (node of panel.body.children) { if (node.kind == 'button') { const label = #uppercase(node.text); controls[label] = rect(node,x,y); } }
	emit('locator-controls',controls);
	for (name of ['Size','Dist','Name']) {
		view.find('button','text','Sort: ' + name).emit('click',{});
		const lists = view.live('scrollview'); const list = lists[0]; const row = list.children[0];
		test.assert(row.active); emit('locator-' + name,{label:#uppercase(row.text),bounds:[x+list.left,y+list.top,x+728-list.right-row.right,y+list.top+row.height]});
	}
	view.root.remove();
};
const locator_camera = () => {
	const v = display(1024);
	const p = {modules:{bottom_bar:{height:256,pp:{sections:{objects_list:{selected_tile:null}}}},menu:{close_all:() => {}}},glsmac:{},game:{}};
	p.ui = v.ui; const tile = {x:19,y:67}; const owner = {id:1};
	const base = {id:0,name:'Gaia\'s Landing',get_tile:() => { return tile; },get_owner:() => { return owner; },get_size:() => { return 1; }};
	const camera = {tile:tile,city:false}; const game = p.game;
	game.get_player = () => { return owner; }; game.get_turn = () => { return 1; };
	game.get_bm = () => { return {get_bases:() => { return [base]; }}; };
	game.get_tm = () => { return {get_map_width:() => { return 40; }}; };
	game.select_base = (city) => { camera.tile = city.get_tile(); camera.city = true; };
	game.center_tile = (target) => { camera.tile = target; };
	const mgr = #include('../default/ui/parts/game/popup/popup');
	p.modules.popup = mgr; mgr.available_popups = ['base_locator']; mgr.no_sliding = true; mgr.init(p);
	const open = #include('../default/ui/parts/game/base_locator');
	for (step of ['initial','pan','open','sort-size','sort-distance','sort-name','zoom','city-closed','pan-again','open-for-cancel','cancel','open-for-ok','ok']) {
		if (step == 'pan' || step == 'pan-again') {
			const pick = test.world_map_tile(176.0/239.0,86.0/119.0,40,80); camera.tile = {x:pick[0],y:pick[1]};
		}
		if (step == 'open' || step == 'open-for-cancel' || step == 'open-for-ok') { test.assert(open(p)); }
		for (action of [['sort-size','Sort: Size'],['sort-distance','Sort: Dist'],['sort-name','Sort: Name'],['zoom','Zoom'],['cancel','Cancel'],['ok','OK']]) {
			if (step == action[0]) { v.find('button','text',action[1]).emit('click',{}); }
		}
		if (step == 'city-closed') { camera.city = false; }
		emit('locator-camera-' + step,{tile:[camera.tile.x,camera.tile.y],locator:mgr.is_shown()});
	}
	v.root.remove();
};
const datalinks = () => {
	const view = display(1024); const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}},glsmac:{},game:{}}; p.ui = view.ui;
	const mgr = #include('../default/ui/parts/game/popup/popup'); mgr.available_popups = ['datalinks']; mgr.no_sliding = true; mgr.init(p);
	const docs = {ids:() => { return []; }};
	const techs = [{id:1,name:'Adaptive Doctrine',prerequisites:[(0 - 1),(0 - 1)]},{id:2,name:'Adaptive Economics',prerequisites:[(0 - 1),(0 - 1)]}];
	const library = #include('../default/game/datalinks').catalog(docs,techs,[]);
	emit('links-before',mgr.is_shown()); mgr.set('datalinks',{library:library}); mgr.show('datalinks'); const panel = mgr.popup_defs.datalinks;
	const click = (label) => { view.find('button','text',label).emit('click',{}); };
	for (step of ['open','technologies','economics','back1','back2']) {
		if (step == 'technologies') { click('TECH ADVANCES'); }
		if (step == 'economics') { click('Adaptive Economics'); }
		if (step == 'back1' || step == 'back2') { click('BACK'); }
		const buttons = {}; const active = {}; const panes = [];
		for (node of panel.body.children) {
			if (node.kind == 'button') { buttons[node.text] = rect(node,0,0); active[node.text] = node.active; }
			if (node.kind == 'panel') { panes :+ rect(node,0,0); }
		}
		const key = #to_string(panel.view.article); test.assert(#sizeof(panes) >= 2);
		emit('links-' + step,{buttons:buttons,active:active,panes:panes,title:#uppercase(library.articles[key].title)});
	}
	click('EXIT'); emit('links-close',mgr.is_shown()); view.root.remove();
};
const city = (width) => {
	const v = display(width); const h = v.ui.get_height();
	const screen = {sections:{},production_selection:null}; screen.body = v.root.panel({});
	const p = {game:{},modules:{bottom_bar:{height:256}},utils:{}}; p.ui = v.ui; p.body = screen.body;
	for (part of ['middle_area','buttons','top_buttons']) {
		const module = #include('../default/ui/parts/game/popup/base_screen/' + part);
		module.body = module.init(p); screen.sections[part] = module;
	}
	const dialog = {}; dialog.el = v.root.window({});
	#include('../default/ui/parts/game/popup/base_screen/viewport')(screen,dialog,p);
	const rows = {}; const body_x = (width - 680) / 2; const y = dialog.el.top + screen.body.top;
	const middle = screen.sections.middle_area; const top = screen.sections.top_buttons; const footer = screen.sections.buttons;
	for (b of middle.tab_buttons) { const key = #lowercase(b.text); rows[key] = rect(b,(width-middle.area.width)/2,y+middle.area.top); }
	let i = 0;
	for (id of ['explore','discover','governor-previous','governor','governor-next','build','conquer']) {
		rows[id] = rect(top.all_buttons[i],body_x+top.buttons.left,y+top.buttons.top); i++;
	}
	for (b of footer.buttons) { const key = #lowercase(b.text); rows[key] = rect(b,body_x+footer.frame.left,y+footer.frame.top); }
	emit('city-' + #to_string(width),rows);
	const hud = #js_call('ui/world-layout','hudButtons',{width:width,height:h,classic:true});
	emit('map-' + #to_string(width),{menu:rect(hud.menu,0,0),commlink:rect(hud.commlink,0,0)});
	let prev = 0;
	for (tab of [0,1,2,0]) {
		middle.tab_buttons[prev].emit('off',{}); middle.tab_buttons[tab].emit('on',{});
		let selected = '';
		for (page of middle.available_pages) { if (middle.pages[page].el.visible) { selected = page; } }
		emit('tab-' + #to_string(width) + '-' + #to_string(prev) + '-' + #to_string(tab),selected);
		prev = tab;
	}
	const city_screen = #include('../default/ui/parts/game/popup/base_screen');
	city_screen.p = p; city_screen.p.modules.preferences = {enabled:(name) => { return true; }};
	city_screen.sections = {}; city_screen.sections.bottom_bar = {}; city_screen.sections.bottom_bar.frame = v.root.panel({});
	city_screen.first_visit = true; city_screen.on_show();
	const guide = city_screen.guide; const controls = {};
	for (b of guide.children) {
		if (b.kind == 'button') {
			const x = guide.left + b.left; const bottom = h - guide.bottom - b.bottom;
			controls[b.text] = [x,bottom-b.height,x+b.width,bottom];
		}
	}
	emit('city-guide-' + #to_string(width),controls); test.assert(#sizeof(middle.tab_buttons) == 3 && #sizeof(top.all_buttons) == 7); v.root.remove();
};
const menus = () => {
	const v = display(800); const menu = #include('../default/ui/parts/game/menu/menu');
	const p = {glsmac:{config:{},load_smac_text:#include('./_ingame_menu_text_fixture')}};
	p.glsmac.config['ui-edition'] = 'classic'; p.ui = v.ui;
	menu.init(p); menu.open('left_menu'); const root = menu.menus.left_menu;
	const root_y = 600 - root.el.height - root.el.bottom; const rows = [];
	for (item of root.items) { rows :+ [item.el.text,root_y+item.el.top]; }
	emit('menu-headers',rows); v.find('button','text','HQ').emit('click',{});
	const child = menu.menus.left_menu_hq.el;
	emit('menu-hq',[child.left,child.top,child.left+child.width,child.top+child.height]);
	test.assert(menu.menus.left_menu_hq.is_open); v.root.remove();
};
const workshop = () => {
	const f = #include('./_design_workshop_ui_fixture')('Ecology',10,'Citizen','classic');
	f.view.ui.get_width = () => { return 1024; }; f.view.ui.get_height = () => { return 768; };
	const editor = f.open(); editor.dialogs.tour();
	const guide = editor.modal; const buttons = {};
	for (b of guide.children) { if (b.kind == 'button') { buttons[b.text] = rect(b,guide.left,guide.top); } }
	emit('workshop-guide',buttons); f.click('CONTINUE');
	const actions = {};
	for (b of editor.actions.children) { if (b.kind == 'button' && b.visible) { actions[b.text] = rect(b,editor.actions.left,editor.actions.top); } }
	emit('workshop-ready',actions); f.click('DONE'); emit('workshop-done',editor.closed); test.assert(editor.closed);
};
const social = () => {
	const f = test.natural_startup_fixture(16,16,'flat-arid');
	#include('./_natural_startup_mechanics')(f);
	f.initialize_single_player('GAIANS','Citizen'); f.start_world();
	const game = mocks.events();
	game.get_player = () => { return f.game.get_player(); }; game.get_turn = () => { return f.game.get_turn(); };
	game.is_started = () => { return f.game.is_started(); }; game.is_turn_complete = (id) => { return f.game.is_turn_complete(id); };
	game.event = (name,data) => {
		const e = {caller:game.get_player().id}; e.game = f.game; e.data = data;
		f.with_write(() => { #include('../default/game/event/set_social_policy').apply(e); });
		game.emit('event_result',{name:name,caller:e.caller,success:true,data:data});
	};
	const view = display(1024);
	const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}},glsmac:{}};
	p.ui = view.ui; p.game = game; p.root = view.root;
	const manager = #include('../default/ui/parts/game/popup/popup');
	manager.available_popups = ['social_engineering']; manager.no_sliding = true; manager.init(p);
	const panel = manager.popup_defs.social_engineering;
	for (step of [
		['intro','open'],['opening','social-continue'],['lock-labs','social-labs-lock'],['raise-psych','social-psych-increase'],
		['reset','social-reset'],['raise-after-reset','social-psych-increase'],['cancel','social-cancel'],['reopen-after-cancel','open'],
		['edit-for-ok','social-psych-increase'],['ok','social-ok'],['reopen-after-ok','open'],['unlock-labs','social-labs-lock'],
		['lower-labs','social-labs-decrease'],['commit-saved-rates','social-ok'],['preview-saved-rates','open'],['close-for-save','social-ok'],
		['save-open','open-file'],['save-name','type'],['saved','write'],['reopen-for-change','open'],['lower-psych','social-psych-decrease'],['commit-change','social-ok'],
		['reopen-changed','open'],['close-for-load','social-cancel'],['load-open','open-save'],['load-summary','summary'],['loaded','load'],['allocation-restored','open'],
	]) {
		const action = step[1];
		if (action == 'open') { test.assert(panel.open()); }
		else if (action == 'open-file') {
			const ui_game = {}; ui_game.game = f.game; ui_game.ui = view.ui;
			#include('../default/ui/parts/game/save_game')(ui_game,'', (name) => { test.assert(name == 'TRACE.SAV'); });
		}
		else if (action == 'type') { const inputs = view.live('input'); inputs[0].value = 'TRACE.SAV'; }
		else if (action == 'open-save') {
			const glsmac = {config:{}}; glsmac.config['ui-edition'] = 'classic'; glsmac.game = f.game; glsmac.ui = view.ui;
			glsmac.load_game = (name,automatic) => { f.load_playable_world(name); };
			#include('../default/ui/parts/game/load_game')(glsmac,'TRACE.SAV',(name) => {});
		}
		else if (action == 'write' || action == 'summary' || action == 'load') {
			const windows = view.live('window'); const w = windows[#sizeof(windows)-1]; let clicked = false;
			for (b of w.children) { if (b.kind == 'button' && b.text == (action == 'write' ? 'SAVE' : 'OK')) { b.emit('click',{}); clicked = true; break; } }
			test.assert(clicked);
		}
		else { view.find('button','id',action).emit('click',{}); }
		const buttons = {}; let file = null;
		if (action == 'open-file' || action == 'type' || action == 'open-save' || action == 'summary') {
			const windows = view.live('window'); const w = windows[#sizeof(windows)-1];
			file = {buttons:{},labels:[]};
			for (node of w.children) {
				if (node.kind == 'input') { file.field = rect(node,w.left,w.top); file.name = node.value; }
				if (node.kind == 'text') { file.labels :+ #uppercase(node.text); }
				if (node.kind == 'button') {
					const label = #uppercase(node.text);
					if (action == 'summary') {
						const x = w.left+node.left; const bottom = w.top+w.height-node.bottom;
						file.buttons[label] = [x,bottom-node.height,x+node.width,bottom];
					} else { file.buttons[label] = rect(node,w.left,w.top); }
				}
			}
		}
		if (manager.is_shown()) {
			for (b of panel.body.children) { if (b.kind == 'button') { buttons[b.id] = rect(b,0,0); } }
		}
		const rates = game.get_player().get_social_allocation();
		if (manager.is_shown() && !panel.tour) { test.assert(rates == panel.draft.allocation); }
		emit('social-' + step[0],{buttons:buttons,shown:manager.is_shown(),rates:rates,locks:panel.session.locks,file:file,saved:f.game.has_save('TRACE')});
	}
	view.root.remove(); f.retire();
};
behavior.group_staged([
	{name:'Mounted large city controls',run:() => { city(1024); }},
	{name:'Mounted compact city controls',run:() => { city(800); }},
	{name:'Choose Production wide page',run:() => { production(1024,false); }},
	{name:'Choose Production compact page',run:() => { production(800,false); }},
	{name:'Queue wide insert and delete',run:() => { production(1024,true); }},
	{name:'Queue compact focus',run:() => { production(800,true); }},
	{name:'Wide audio preference draft and commit',run:() => { prefs(1024,'audio'); }},
	{name:'Compact audio preference draft and commit',run:() => { prefs(800,'audio'); }},
	{name:'Workshop tour and Done',run:workshop},
	{name:'Tutorial preference draft and commit',run:() => { prefs(1024,'game'); }},
	{name:'Headquarters icon selections',run:reports},
	{name:'Classic Headquarters cascade',run:menus},
	{name:'Locator selection and sorting',run:locator},
	{name:'Base Locator camera callbacks',run:locator_camera},
	{name:'Datalinks category and history',run:datalinks},
	{name:'Classic social controls through save and load',run:social},
]);
