const behavior = #include('./_behavior');
const mocks = #include('./_ui_mocks');

behavior.scenario('Six Map menu commands and shortcuts dispatch the same camera actions', () => {
	const map = #include('../default/ui/parts/game/menu/map_view');
	const commands = [
		['Z','Z',{},'in'], ['X','X',{},'out'],
		['Shift+Z','Z',{shift:true},'standard_in'], ['Shift+X','X',{shift:true},'standard_out'],
		['Ctrl+Z','Z',{ctrl:true},'full_in'], ['Ctrl+X','X',{ctrl:true},'full_out'],
	];
	const entries = []; for (row of commands) { entries :+ {shortcut:row[0]}; }
	const menu = {headers:[{source:'MAP',entries:entries}],menus:{left_menu:{is_open:true,clear_active:() => {}},left_menu_map:{is_open:true}}};
	const calls = [];
	menu.close = (name) => { test.assert(name == 'left_menu_map'); menu.menus.left_menu_map.is_open = false; };
	map.bind(menu,{glsmac:{zoom_map:(action) => { calls :+ (action + ''); return true; }}});
	let i = 0;
	for (row of commands) {
		menu.menus.left_menu_map.is_open = true; menu.headers[0].entries[i].open();
		test.assert(calls[i] == row[3] && !menu.menus.left_menu_map.is_open && menu.menus.left_menu.is_open);
		test.assert(map.key(row[1],row[2]) == calls[i]); i++;
	}
	test.assert(map.key('X',{alt:true}) == null);
});

behavior.scenario('Checkbox drafts survive tabs, Cancel discards and OK applies', () => {
	const view = mocks.display(); view.ui.get_width = () => { return 800; }; view.ui.get_height = () => { return 600; };
	const state = {names:true, blink:false, sfx:true, music:true, main:true, level:95};
	const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}},game:{}};
	p.ui = view.ui;
	p.glsmac = {
		map_display_preferences:(names,blink,edge,production) => { state.names = names; state.blink = blink; },
		audio_levels:(enabled,main,effects,music,voice) => { state.main = enabled; state.level = effects; },
		sfx_enabled:(on) => { if (#is_defined(on)) { state.sfx = on; } return state.sfx; },
		music_enabled:(on) => { if (#is_defined(on)) { state.music = on; } return state.music; },
	};
	const manager = #include('../default/ui/parts/game/popup/popup');
	manager.available_popups = ['preferences']; manager.no_sliding = true; manager.init(p);
	const click = (text) => { view.find('button','text',text).emit('click',{}); };
	const prefs = manager.popup_defs.preferences;
	p.modules.preferences.open('game'); click('PAUSE AT END OF TURN.'); click('MAP PREFERENCES'); click('SHOW BASE NAMES.');
	click('PREFERENCES'); test.assert(prefs.draft['PAUSE AT END OF TURN.'] && state.names);
	click('CANCEL'); p.modules.preferences.open('map'); test.assert(prefs.draft['SHOW BASE NAMES.'] && !prefs.draft['PAUSE AT END OF TURN.']);
	click('SHOW BASE NAMES.'); click('WARNING PREFERENCES'); click('MORE'); test.assert(prefs.page == 'warning-continuation');
	click('BACK'); click('STOP FOR NEW FACILITIES BUILT.'); click('AUTOMATION PREFERENCES'); click('OK');
	test.assert(!state.names && !prefs.committed['STOP FOR NEW FACILITIES BUILT.']);
	p.modules.preferences.open('audio'); click('WHOLE UNIT BLINKS.'); test.assert(!state.blink);
	view.find('scrollbar','value',95.0).emit('change',{value:23.0}); test.assert(state.level == 23);
	click('MAIN ON'); test.assert(!state.main && !state.sfx && !state.music);
	click('CANCEL'); p.modules.preferences.open('audio'); test.assert(!prefs.draft['WHOLE UNIT BLINKS.'] && prefs.volumes.SFX == 23);
	click('MAIN OFF'); click('WHOLE UNIT BLINKS.'); click('OK'); test.assert(state.blink && state.main && state.music);
	view.root.remove();
});


behavior.scenario('Game preferences read native turn settings and apply only on confirmation', () => {
	const v = mocks.display(); v.ui.get_width = () => { return 800; };
	const state = {autosave:false, automatic:false};
	const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}},game:{},glsmac:{}};
	p.ui = v.ui;
	p.game.get_settings = () => { return {local:{game_mode:'single',network_type:'none'}}; };
	p.game.get_autosave = () => { return state.autosave; };
	p.game.get_opening_state = () => { return {automatic_end_turn:state.automatic}; };
	p.game.set_autosave = (enabled) => { state.autosave = enabled; };
	p.game.set_auto_end_turn = (enabled) => { state.automatic = enabled; };
	const manager = #include('../default/ui/parts/game/popup/popup');
	manager.available_popups = ['preferences']; manager.no_sliding = true; manager.init(p);
	const click = (text) => { v.find('button','text',text).emit('click',{}); };
	for (action of ['CANCEL','OK']) {
		p.modules.preferences.open('game');
		const draft = manager.popup_defs.preferences.draft;
		test.assert(!draft['AUTOSAVE EACH TURN.'] && draft['PAUSE AT END OF TURN.']);
		click('AUTOSAVE EACH TURN.'); click('PAUSE AT END OF TURN.');
		click(action);
		test.assert(state.autosave == (action == 'OK') && state.automatic == (action == 'OK'));
	}
	v.root.remove();
});

behavior.scenario('Native camera pitch and World Map picks in the compact viewport', () => {
	const commands = ['in','out','out','in','standard_out','full_in','in','full_out','out','standard_in'];
	const pitches = test.map_pitches(commands);
	test.assert(pitches == [96,112,96,88,96,64,200,200,8,8,96]);
	const east = test.map_edge_target(19,67,1,0); test.assert(east == [23,67]);
	#print('EDGE_PAN ' + #to_string(east[0]) + ' ' + #to_string(east[1]));
	test.assert(test.map_edge_target(1,1,(0 - 1),(0 - 1)) == [37,1]);
	for (row of [[671,482,19,33],[711,528,25,65]]) {
		const tile = test.world_map_tile(#to_float(row[0] - 556) / 239.0,#to_float(row[1] - 432) / 119.0,40,80);
		test.assert(tile == [row[2],row[3]]);
		#print('WORLD_MAP_PICK ' + #to_string(row[0]) + ' ' + #to_string(row[1]) + ' ' + #to_string(tile[0]) + ' ' + #to_string(tile[1]));
	}
	for (preset of [[64,13,13],[200,5,5],[96,9,9]]) {
		test.assert(test.map_view_steps(800,600,preset[0]) == [preset[1],preset[2]]);
	}
	for (let i = 0; i < #sizeof(pitches); i++) { #print('MAP_PITCH ' + #to_string(i) + ' ' + #to_string(pitches[i])); }
});

behavior.scenario('Map cascade fits the two measured viewports', () => {
	const source = #include('./_ingame_menu_text_fixture');
	for (size of [[800,600,139,247,251,14],[1024,768,140,1,313,20]]) {
		const view = mocks.display(); const width = size[0] + 0; const height = size[1] + 0;
		view.ui.get_width = () => { return width; }; view.ui.get_height = () => { return height; };
		const menu = #include('../default/ui/parts/game/menu/menu');
		const p = {glsmac:{load_smac_text:source}}; p.ui = view.ui;
		menu.init(p); menu.open('left_menu'); view.find('button','text','MAP').emit('click',{});
		const child = menu.menus.left_menu_map.el;
		test.assert(child.left == size[2] && child.top == size[3] && child.width == size[4]);
		let index = 0;
		for (row of menu.menus.left_menu_map.rows) {
			if (index >= 2 && index < 8) {
				const y = child.top + row.el.top;
				test.assert(row.el.height == size[5]);
				#print('MAP_MENU_ROW ' + #to_string(width) + ' ' + #to_string(index) + ' ' + #to_string(child.left) + ' ' +
					#to_string(y) + ' ' + #to_string(child.left + child.width) + ' ' + #to_string(y + row.el.height));
			}
			index++;
		}
		const full_height = child.height + 0;
		menu.modules = {preferences:{enabled:(name) => { return false; }}};
		menu.apply_menu_mode('left_menu_map'); test.assert(child.height < full_height);
		for (let j = 2; j < 8; j++) { test.assert(menu.menus.left_menu_map.rows[j].el.is_visible()); }
		view.root.remove();
	}
});

behavior.scenario('TCP Host and Join submit names, retry enumeration and return to the title', () => {
	for (role of ['server','client']) {
		const fixture = mocks.menu_popup(); const view = fixture.view;
		const settings = {local:{account:{}},global:{}};
		const i = {steps:{},attempts:0}; i.ui = view.ui; i.ui.get_width = () => { return 1024; };
		i.settings = settings; i.popup = fixture.popup; i.glsmac = fixture.m.glsmac; i.glsmac.tcp_address_entry = false;
		i.glsmac.game = mocks.events(); i.glsmac.game.get_settings = () => { return settings; };
		i.glsmac.connect = () => {
			i.attempts = i.attempts + 1; const connection = mocks.events();
			connection.open = (callback) => {}; connection.close = () => {}; return connection;
		};
		for (name of ['type','role','host','join','lobby']) { i.steps['multiplayer_' + name] = #include('../default/ui/parts/mainmenu/steps/multiplayer_' + name); }
		i.popup.show({title:'TITLE',width:10,height:10,generator:(body) => {}});
		i.steps.multiplayer_type(i);
		const button = (text) => { view.find('button','text',text).emit('click',{}); };
		button('OK'); const lists = view.live('choicelist'); lists[0].value = role; button('OK');
		const fields = view.live('input'); test.assert(#sizeof(fields) == (role == 'server' ? 2 : 1));
		fields[0].value = role == 'server' ? 'Trace Session' : 'Trace Guest';
		if (role == 'server') { fields[1].value = 'Trace Host'; }
		button('OK'); test.assert(i.attempts == 1);
		i.connection.emit('error',{message:'provider unavailable'});
		if (role == 'client') {
			test.assert(settings.local.remote_address == '127.0.0.1' && settings.local.player_name == 'Trace Guest');
			const error = view.live('window'); test.assert(error[0].title == 'Game Not Found');
			button('Try Again'); test.assert(i.attempts == 2);
			i.connection.emit('error',{message:'provider unavailable'}); button('OK');
		} else { test.assert(settings.global.game_name == 'Trace Session' && settings.local.player_name == 'Trace Host'); }
		const title = view.live('window'); test.assert(title[0].title == 'TITLE'); view.root.remove();
	}
});

behavior.scenario('Viewport origin offsets and movement mixer gain across the observed commands', () => {
	for (width of [800,1024]) {
		const height = width == 800 ? 600 : 768;
		for (pitch of [96,112,88,64,200]) {
			const steps = test.map_view_steps(width,height,pitch);
			test.assert((steps[0] + steps[1]) % 2 == 0);
			#print('VIEW_STEPS ' + #to_string(width) + ' ' + #to_string(pitch) + ' ' + #to_string(steps[0]) + ' ' + #to_string(steps[1]));
		}
	}
	for (width of [800,1024]) {
		const height = width == 800 ? 600 : 768;
		const origin_y = width == 800 ? 432 : 599;
		for (tile of [[19,33],[19,35],[25,65],[19,67]]) {
			const frame = test.map_frame_bounds(width,height,96,tile[0],tile[1]);
			#print('MINIMAP_FRAME ' + #to_string(width) + ' ' + #to_string(tile[0]) + ' ' + #to_string(tile[1]) + ' ' +
				#to_string(width - 244 + frame[0]) + ' ' + #to_string(origin_y + frame[1]) + ' ' +
				#to_string(width - 244 + frame[2]) + ' ' + #to_string(origin_y + frame[3]));
		}
	}
	for (level of [95,23,0]) {
		const gain = test.map_sfx_level(level);
		test.assert(gain >= 0.0 && gain <= 1.0);
		#print('SFX_PERCENT ' + #to_string(level) + ' ' + #to_string(#round(gain * 100.0)));
	}
});

behavior.scenario('Capital context menus restore focus and open the owned base', () => {
	const v = mocks.display(); v.ui.get_width = () => { return 1024; };
	const state = {detailed:false,opened:false};
	const city = {id:8,get_tile:() => { return {x:19,y:67}; },get_owner:() => { return {id:1}; },get_production:() => { return {choice_id:'unit'}; },
		get_production_choices:(all) => { return [{id:'unit',name:'Formers'}]; }};
	const p = {modules:{menu:{menus:{left_menu:{}}},popup:{is_shown:() => { return false; }}}};
	p.ui = v.ui; p.modules.menu.menus.left_menu.el = v.root;
	p.modules.preferences = {enabled:(key) => { return key == 'DETAILED RIGHT-CLICK MENUS.' ? state.detailed : true; }};
	p.game = mocks.events(); p.game.get_player = () => { return {id:1}; }; p.game.get_bm = () => { return {get_bases:() => { return [city]; }}; };
	p.game.select_base = (base) => { state.opened = base.id == city.id; };
	#include('../default/ui/parts/game/menu/base_context')(p);
	for (mode of [false,true]) {
		state.detailed = mode;
		p.game.emit('base_context',{base_id:8,x:507,y:312}); const buttons = v.live('button');
		test.assert(#sizeof(buttons) == (mode ? 19 : 17));
		const panels = v.live('panel'); const panel = panels[0];
		test.assert(panel.top == (mode ? 1 : 314));
		for (b of buttons) { #print('CONTEXT_ROW ' + (mode ? 'detailed' : 'simple') + ' ' + #to_string(b.top / 20) + ' ' + b.text); }
		if (mode) { v.find('button','text','ZOOM TO BASE').emit('click',{}); test.assert(state.opened); }
		else { const windows = v.live('window'); windows[0].emit('keydown',{code:'ESCAPE'}); }
		test.assert(#sizeof(v.live('window')) == 0);
	}
	p.modules.bottom_bar = {pp:{sections:{object_preview:{offer_airdrop:(tile) => { return tile.x == 19 && tile.y == 67; }}}}};
	p.game.emit('base_context',{base_id:8,x:507,y:312}); test.assert(#sizeof(v.live('window')) == 0);
	v.root.remove();
});

behavior.scenario('Stock faction rows keep their name bands and selection through Down', () => {
	const fixture = #include('./_faction_controls_fixture'); const f = fixture.create(); fixture.show(f.m);
	const windows = f.view.live('window'); const picker = windows[0]; const rows = [];
	for (b of f.view.live('button')) {
		for (cls of #split(b.class,' ')) { if (cls == 'faction-row') { rows :+ b; } }
	}
	test.assert(#sizeof(rows) == 7 && picker.left == 0 && picker.top == 8);
	for (let i = 0; i < 7; i++) { test.assert(rows[i].height == 19 && rows[i].top == 99 + i * 19); }
	const name = rows[1].text + '';
	picker.emit('keydown',{code:'DOWN',modifiers:{}});
	test.assert(rows[1].text == name && rows[1].class == 'popup-list-button faction-row faction-row-active popup-choice-active');
	f.view.root.remove();
});

behavior.scenario('Credits scroll upwards and a background click restores the title', () => {
	const f = mocks.menu_popup(); f.m.ui = f.view.ui; f.m.ui.get_width = () => { return 1024; };
	f.popup.show({title:'TITLE',width:10,height:10,generator:(body) => {}}); f.m.popup = f.popup;
	#include('../default/ui/parts/mainmenu/steps/credits')(f.m);
	const heading = f.view.find('text','text','GLSMAC');
	const before = heading.top + 0;
	const timer = f.view.timers[#sizeof(f.view.timers) - 1]; timer.tick();
	test.assert(heading.top == before - 1);
	for (panel of f.view.live('panel')) { if (panel.handler_count('mousedown') > 0) { panel.emit('mousedown',{}); break; } }
	const windows = f.view.live('window'); test.assert(windows[0].title == 'TITLE'); f.view.root.remove();
});

behavior.scenario('Report side panes, summary and footer adapt to both stock viewports', () => {
	for (size of [[800,600],[1024,768]]) {
		const v = mocks.display(); const w = size[0] + 0; const h = size[1] + 0;
		v.ui.get_width = () => { return w; }; v.ui.get_height = () => { return h; };
		const p = {}; p.ui = v.ui;
		const panes = #include('../default/ui/parts/game/report_panes')(p,'Summary'); let clicked = false;
		const close = panes.action('Close',248,() => { clicked = true; });
		for (name of ['left','middle','right']) {
			const el = panes[name]; const y = h - el.bottom - el.height;
			#print('REPORT_REGION ' + #to_string(w) + ' ' + name + ' ' + #to_string(el.left) + ' ' + #to_string(y) + ' ' +
				#to_string(el.left + el.width) + ' ' + #to_string(y + el.height));
		}
		close.emit('click',{}); test.assert(clicked && close.width == 246 && close.height == 20);
		panes.close(); test.assert(#sizeof(v.live('panel')) == 0); v.root.remove();
	}
});

behavior.scenario('Gamma preview and Cancel preserve the previous setting', () => {
	const v = mocks.display(); let value = 100;
	const mount = () => { return #include('../default/ui/parts/game/preferences/gamma')(v.ui,value,(chosen) => { value = chosen; }); };
	mount(); test.assert(v.find('text','text','1.000000').is_visible());
	const bar = v.find('scrollbar','value',100.0); bar.emit('change',{value:101.0});
	test.assert(v.find('text','text','1.010000').is_visible());
	v.find('button','text','CANCEL').emit('click',{}); test.assert(value == 100);
	mount(); test.assert(v.find('text','text','1.000000').is_visible()); v.root.remove();
});

behavior.scenario('World and Detail Map clicks switch the surface and own their hover tips', () => {
	const v = mocks.display(); v.ui.get_width = () => { return 800; }; v.ui.get_height = () => { return 600; };
	const g = mocks.events(); g.get_year = () => { return 2101; };
	g.get_player = () => { return {id:0,get_energy_state:() => { return {credits:11}; }}; };
	const p = {modules:{popup:{}}}; p.game = g; p.ui = v.ui; p.el = v.root;
	#include('../default/ui/parts/game/bottom_bar/mini_map').init(p);
	const world = v.find('widget','type','minimap'); const detail = v.find('panel','width',239);
	for (row of [['World Map',674],['Detail Map',730]]) {
		const b = v.find('button','text',row[0]); b.emit('mouseover',{});
		const tip = v.find('panel','width',65); test.assert(tip.left == row[1] && tip.bottom == 42 && tip.height == 14);
		b.emit('mouseout',{}); test.assert(tip.removed); b.emit('click',{});
	}
	test.assert(detail.is_visible() && !world.is_visible() && detail.emit('mousedown',{}));
	v.find('button','text','World Map').emit('click',{}); test.assert(world.is_visible() && !detail.is_visible()); v.root.remove();
});

behavior.scenario('Custom Rules checkbox drafts, Cancel and Standard Rules restore the surveyed rows', () => {
	const fixtures = #include('./_faction_controls_fixture'); const f = fixtures.create();
	const text = #include('./_research_text_fixture');
	f.m.glsmac.load_smac_text = (name,format) => { return test.parse_smac_text(name == 'script.txt' ? text.script : text.labels,format); };
	f.native.game.get_settings().global.rules.set_blind_research(true);
	const open = #include('../default/ui/parts/mainmenu/steps/customize_rules');
	const checks = () => {
		const result = [];
		for (b of f.view.live('button')) { if (b.width == 18 && b.height == 18) { result :+ b; } }
		test.assert(#sizeof(result) == 18); return result;
	};
	const sample = (step,rows) => { let s = ''; for (b of rows) { s += (b.text == 'X' ? '1' : '0'); } #print('RULE_CHECKS ' + step + ' ' + s); };
	open(f.m); let rows = checks(); sample('custom-rules-open',rows);
	rows[11].emit('click',{}); sample('survey-unchecked',rows);
	f.view.find('button','text','Never mind').emit('click',{});
	open(f.m); rows = checks(); test.assert(rows[11].text == 'X');
	rows[11].emit('click',{}); f.view.find('button','text','Restore Standard').emit('click',{}); sample('reset',rows);
	f.view.root.remove();
});

behavior.scenario('Regular and base grid follow menu, preference and world changes', () => {
	const v = mocks.display(); const p = {game:mocks.events(),glsmac:{}}; p.root = v.root;
	p.game.get_player = () => { return {id:2}; };
	p.game.get_known_tiles = (id,seen) => { test.assert(id == 2 && seen); return [[19,67]]; };
	const calls = [];
	p.glsmac.map_grid = (tiles,regular,ocean,bases) => { calls :+ [#sizeof(tiles),regular,ocean,bases]; };
	const grid = #include('../default/ui/parts/game/menu/map_grid')(p);
	grid.toggle('regular'); grid.toggle('bases'); p.game.emit('turn',{});
	const old = {}; const next = {};
	for (key of ['SHOW MAP GRID.','SHOW MAP GRID IN OCEAN SQUARES.','SHOW BASE GRID.']) { old[key] = false; next[key] = false; }
	next['SHOW MAP GRID IN OCEAN SQUARES.'] = true; grid.apply(next,old);
	grid.toggle('regular'); grid.toggle('bases'); p.game.emit('unit_move',{});
	test.assert(calls == [[1,true,false,false],[1,true,false,true],[1,true,false,true],
		[1,true,true,true],[1,false,true,true],[0,false,true,false]]);
	v.root.remove();
});

behavior.scenario('City production buttons show and release the two surveyed tooltip shells', () => {
	const v = mocks.display(); const queue = #include('../default/ui/parts/game/popup/base_screen/bottom_bar/queue');
	const p = {utils:{}}; p.body = v.root; p.ui = v.ui; queue.init(p);
	queue.set({base:{get_production:() => { return {choice_id:'Formers'}; },get_production_choices:(all) => { return []; },workshop_hurry_quote:() => {}}});
	for (row of [['HURRY',167],['CHANGE',215]]) {
		const b = v.find('button','text',row[0]); b.emit('mouseover',{});
		const tip = v.find('panel','width',row[1]); const y = 768 - tip.bottom - tip.height;
		#print('CITY_TIP ' + row[0] + ' ' + #to_string(tip.left) + ' ' + #to_string(y) + ' ' + #to_string(tip.left + tip.width) + ' ' + #to_string(y + tip.height));
		b.emit('mouseout',{}); test.assert(tip.removed);
	}
	v.root.remove();
});

behavior.scenario('Laboratory card and dependent button locations follow the compact and wide report', () => {
	for (size of [[800,600,3],[1024,768,2]]) {
		const v = mocks.display(); const h = size[1] + 0; const w = size[0] + 0;
		const p = {game:{technologies:{category:(id) => { return 1; }}}}; p.ui = v.ui; p.ui.get_height = () => { return h; };
		const rules = [{id:0,name:'Current',prerequisites:[(0 - 1),(0 - 1)]}];
		for (let i = 0; i < size[2]; i++) { rules :+ {id:i + 1,name:'Linked ' + #to_string(i),prerequisites:[0,(0 - 1)]}; }
		const input = {diagram:0}; input.rules = rules;
		#include('../default/ui/parts/game/popup/laboratory_diagram')(v.root,p,input,() => { return true; });
		const panels = v.live('panel'); const graph = panels[0]; const card = panels[1];
		const origin = (w - 638) / 2; const y = (w == 800 ? 18 : 6) + 30 + graph.top;
		const col = v.live('scrollview'); const button = v.find('button','text','Linked 0');
		const x = origin + col[0].left; const top = y + col[0].top;
		#print('LAB_CARD ' + #to_string(w) + ' ' + #to_string(origin + card.left) + ' ' + #to_string(y) + ' ' + #to_string(origin + card.left + card.width) + ' ' + #to_string(y + graph.height));
		for (let j = 0; j < size[2]; j++) {
			const link = v.find('button','text','Linked ' + #to_string(j)); const ly = top + link.top;
			#print('LAB_LINK ' + #to_string(w) + ' ' + #to_string(j) + ' ' + #to_string(x) + ' ' + #to_string(ly) + ' ' + #to_string(x + link.width) + ' ' + #to_string(ly + link.height));
		}
		button.emit('click',{}); test.assert(input.diagram == 1); v.root.remove();
	}
});

behavior.scenario('Compact map preset keys and pointer commands retain the opening world and selection', () => {
	const f = #include('./_seeded_gaian_round')(1);
	const view = mocks.display({width:800,height:600});
	view.ui.get_width = () => { return 800; }; view.ui.get_height = () => { return 600; };
	const home_tile = f.scout.get_tile();
	const camera = test.map_zoom_control(home_tile.x,home_tile.y);
	const p = {modules:{popup:{is_shown:() => { return false; }}}};
	p.ui = view.ui; p.root = view.root; p.map = mocks.events(); p.game = f.game;
	const source = #include('./_ingame_menu_text_fixture');
	p.glsmac = {zoom_map:camera.apply,load_smac_text:(name,format) => {
		return source(name,format,#undefined,true);
	}};
	const menu = #include('../default/ui/parts/game/menu/menu');
	const bar = #include('../default/ui/parts/game/bottom_bar/bottom_bar');
	p.modules.menu = menu; p.modules.bottom_bar = bar;
	menu.init(p); bar.init(p);
	#include('../default/ui/parts/game/map_shortcuts')(p);
	const scout = f.scout;
	f.selection_focus(scout.id); menu.selected_unit_id = scout.id + 0;
	const target = scout.get_tile();
	const preview = {}; preview.tile = target; p.map.emit('tile_preview',preview);
	const city = target.get_base();
	const root_menu = menu.menus.left_menu;
	const menu_button = view.find('button','text','MENU');
	const commlink = view.find('button','text','COMMLINK');
	const turn = view.find('button','text','TURN COMPLETE');
	const year = view.find('text','text','Mission Year ' + #to_string(p.game.get_year()));
	const minimap = bar.pp.sections.mini_map.frame;
	const pane = view.find('panel','height',38);
	const hud_top = view.ui.get_height() - bar.height;
	const header_rect = (button) => {
		const el = root_menu.el;
		const y = view.ui.get_height() - el.bottom - el.height + button.top;
		return [el.left + button.left,y,el.left + el.width - button.right,y + button.height];
	};
	const row_rect = (row) => {
		const el = menu.menus.left_menu_map.el;
		const y = el.top + row.el.top - (row.entry.separator == true ? menu.item_height / 2 : 0);
		return [el.left + 0,y,el.left + el.width,y + menu.item_height];
	};
	const inside = (x,y,rect) => { return x >= rect[0] && x < rect[2] && y >= rect[1] && y < rect[3]; };
	const click = (x,y) => {
		if (#is_defined(menu.menus.left_menu_map) && menu.menus.left_menu_map.is_open) {
			for (row of menu.menus.left_menu_map.rows) {
				if (row.entry.separator != true && row.el.is_visible() && inside(x,y,row_rect(row))) {
					test.assert(row.el.emit('click',{})); return {target:#uppercase(row.el.text),point:[x,y]};
				}
			}
		}
		if (root_menu.is_open) {
			for (header of root_menu.items) {
				if (inside(x,y,header_rect(header.el))) { test.assert(header.el.emit('click',{})); return {target:header.el.text,point:[x,y]}; }
			}
		}
		const face = #js_call('ui/world-layout','hudButtons',{width:view.ui.get_width(),height:bar.height}).menu;
		const bx = menu_button.left + 0; const by = hud_top + menu_button.top;
		test.assert(inside(x,y,[bx,by,bx+face.width,by+face.height]),'Pointer missed the mounted controls');
		test.assert(menu_button.emit('click',{})); return {target:menu_button.text,point:[x,y]};
	};
	const sample = (id,input) => {
		const state = f.world_snapshot();
		const w = view.ui.get_width(); const h = view.ui.get_height();
		const zoom = camera.state(w,h,state.world.map.width,state.world.map.height);
		const pitch = zoom.pitch;
		const half = [pitch / 2,pitch / 4];
		const cam = {zoom_factor:zoom.level,pixels_per_tile_xy:[pitch,pitch / 2],pixels_per_half_tile_xy:half,
			target_tile_xy:[zoom.target_x,zoom.target_y],pixel_origin_xy:[zoom.origin_x,zoom.origin_y],top_left_tile_xy:[zoom.left_tile,zoom.top_tile]};
		const layer = {open:root_menu.el.is_visible(),child:false,headers:[],rows:[]};
		if (layer.open) {
			for (row of root_menu.items) { layer.headers :+ [row.el.text,row.el.active == true,header_rect(row.el)]; }
			if (#is_defined(menu.menus.left_menu_map)) {
				const cascade = menu.menus.left_menu_map;
				layer.child = cascade.el.is_visible();
				if (layer.child) {
					const el = cascade.el;
					layer.bounds = [el.left + 0,el.top + 0,el.left + el.width,el.top + el.height];
					for (row of cascade.rows) {
						if (row.el.is_visible()) {
							const item = {bounds:row_rect(row),separator:row.entry.separator == true};
							if (!item.separator) { item.label = #uppercase(row.el.text); item.shortcut = #uppercase(row.hint.text); }
							layer.rows :+ item;
						}
					}
				}
			}
		}
		const focus = f.selected_id();
		test.assert(focus == menu.selected_unit_id,'Menu and native selection disagree');
		const selected = p.game.um.get_unit(focus);
		const xy = selected.get_tile();
		const selected_id = f.unit_runtime_id(selected.id);
		const fx = w - minimap.right - minimap.width; const fy = hud_top + minimap.top;
		const turn_rect = [fx + turn.left,fy + turn.top,fx + turn.left + turn.width,fy + turn.top + turn.height];
		const pane_bottom = h - minimap.bottom - pane.bottom;
		const pane_rect = [fx + pane.left,pane_bottom - pane.height,fx + minimap.width - pane.right,pane_bottom];
		const hud = {menu:menu_button.text,commlink:commlink.text,mission_year:#uppercase(year.text),turn_complete:turn.text,
			hud_anchor:bar.pp.sections.tile_preview.bottom_line.text,campaign_pane:pane_rect,turn_complete_button:turn_rect};
		const name = city.name; const caption = city.get_production_caption();
		const anchors = test.map_anchor_bounds(pitch,zoom.center_x,zoom.center_y,name,caption);
		const actors = {scout:[xy.x,xy.y],base:[city.get_tile().x,city.get_tile().y],name:#uppercase(name),caption:#uppercase(caption),bounds:anchors};
		#print('PRESET_WORLD ' + #json_text_exact([id,state]));
		const selection = {active_unit_runtime_id:selected_id,active_mode:focus != null ? 1 : 0,modal_state:layer.child ? 1 : 0};
		#print('PRESET_STEP ' + #json_text_exact([id,{camera:cam,menu:layer,selection:selection,actors:actors,hud:hud,input:input}]));
	};
	const key = (id,code,modifiers) => {
		test.assert(p.root.emit('keydown',{code:code,modifiers:modifiers}));
		sample(id,(modifiers == {ctrl:true} ? 'ctrl+' : 'shift+') + #lowercase(code));
	};
	sample('map',null);
	key('key-full-out','X',{ctrl:true});
	sample('menu',click(63,370));
	for (preset of [['standard-in',198,311],['standard-out',202,325],['full-in',183,339],['full-out',187,353]]) {
		sample('map-menu-before-' + preset[0],click(21,244));
		sample('click-' + preset[0],click(preset[1],preset[2]));
	}
	sample('menu-closed',click(63,370));
	key('key-standard-in','Z',{shift:true}); key('key-standard-out','X',{shift:true});
	key('key-full-in','Z',{ctrl:true}); key('key-full-out-repeated','X',{ctrl:true});
	view.root.remove(); f.retire();
});
