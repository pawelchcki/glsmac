const behavior = #include('./_behavior');
const emit = (key,data) => { #print('WORLD_LAYOUT ' + key + ' ' + #json_text_exact(data)); };
const locations = #include('../default/game/world/locations');
const capitals = [[19,67],[1,3],[12,8],[37,53],[32,20],[9,13],[14,60]];
const factions = ['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'];
const setup = () => {
	const f = test.natural_startup_fixture(40,80,'flat-arid'); const g = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(factions,'Citizen'); f.configure_declared_world();
	#include('../default/game/computer_land_orders').configure(g);
	f.with_write(() => {
		g.um.define_unit('ScoutRover',{name:'Scout Rover',morale:'STANDARD',type:'static',movement_type:'land',movement_per_turn:2,
			render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
		for (slot in capitals) {
			const pt = capitals[slot]; const owner = g.get_player(slot); const tile = g.tm.get_tile(pt[0],pt[1]);
			g.bm.spawn_base(owner,tile,{facilities:['HEADQUARTERS']});
			g.um.spawn_unit({def:slot == 4 ? 'ScoutRover' : 'ScoutPatrol',owner:owner,tile:tile,morale:1,health:1.0});
		}
	});
	return f;
};
behavior.scenario('All faction locations before Hold and through the first AI round',() => {
	const f = setup(); const g = f.game; const units = g.um.get_units(); const unit = units[0];
	const tiles = locations.tiles(g.tm); test.assert(#sizeof(tiles) == 1600);
	// Emit rows separately to keep Node/WASM line lengths bounded.
	for (let y = 0; y < 80; y++) { const row = []; for (let i=0;i<20;i++) { const tile = tiles[y*20+i]; row :+ tile; } emit('tiles' + #to_string(y),row); }
	emit('ready',locations.entities(g));
	g.event('unit_hold',{unit_id:unit.id}); f.process_events();
	test.assert(unit.get_order() == 'HOLD');
	emit('held',locations.entities(g)); f.with_write(() => { g.advance_turn(2); });
	emit('next',locations.entities(g)); f.retire();
});
behavior.scenario('Scout Patrol settles both patrol legs and the return to its home tile',() => {
	const f = test.natural_startup_fixture(40,80,'flat-arid'); const g = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(factions,'Citizen'); f.configure_declared_world(); f.enable_movement();
	f.with_write(() => {
		g.um.spawn_unit({def:'ScoutPatrol',owner:g.get_player(0),tile:g.tm.get_tile(19,67),morale:1,health:1.0});
		g.um.spawn_unit({def:'ScoutPatrol',owner:g.get_player(1),tile:g.tm.get_tile(1,3),morale:1,health:1.0});
	});
	const units = g.um.get_units(); const unit = units[0];
	const plans = #include('../default/game/terraforming_automation');
	const id = unit.id + 0;
	f.with_write(() => { unit.movement = 1.0; });
	g.event('unit_terraform_plan',{unit_id:unit.id,expected_epoch:0,command:'patrol',target_x:17,target_y:65,
		waypoint_x:(0-1),waypoint_y:(0-1)}); f.process_events();
	for (let i=0;i<4;i++) {
		if (i>0) {
			f.set_declared_turn(i+1); f.with_write(() => { const current = g.um.get_unit(id); current.movement=1.0; plans.enqueue(g,current); }); f.process_events();
		}
		const actor = g.um.get_unit(id); test.assert(actor.get_tile().is_locked(),'Patrol step ' + #to_string(i) + ' ' + #to_string(unit.get_automation()) + ' movement ' + #to_string(unit.movement)); f.finish_unit_move(unit.id); f.process_events();
		emit('patrol' + #to_string(i),[unit.get_tile().x + 0,unit.get_tile().y + 0,#include('../default/game/patrol').display_order(unit)]);
	}
	f.retire();
});
behavior.scenario('Visible menu controls on the first-city HUD',() => {
	const v = #include('./_ui_mocks').display(); const m = #include('../default/ui/parts/game/menu/menu');
	const p = {maybe_quit:(result) => {}}; p.ui = v.ui;
	const source = #include('./_ingame_menu_text_fixture');
	p.glsmac = {load_smac_text:(name,format) => {
		if (name == 'alphax.txt') {
			const deferred = [1,6,7,8,11,12,13,14,15,16,17]; let doc = '#TERRAIN\n';
			for (let i=0;i<20;i++) {
				let req = 'None'; for (index of deferred) { if (index == i) { req = 'Future'; } }
				doc += 'Land ' + #to_string(i) + ',' + req + ',Sea,None,4,Work,q,Q\n';
			}
			return test.parse_smac_text(doc+'#END\n',format);
		}
		return source(name,format);
	}};
	const f = setup(); p.game = f.game; m.init(p);
	const scouts = f.game.um.get_units(); m.selected_unit_id = scouts[0].id;
	const mounted = m.menus.left_menu;
	const headers = () => {
		const controls = [];
		if (mounted.is_open) {
			const y = v.ui.get_height() - mounted.el.bottom - mounted.el.height;
			for (row of mounted.items) {
				const b = row.el;
				controls :+ {label:b.text + '',active:b.active == true,bounds:[b.left + 0,y+b.top,mounted.el.width-b.right,y+b.top+b.height]};
			}
		}
		return controls;
	};
	const phases = []; phases :+ headers();
	m.open('left_menu',{bottom:256,height:166}); phases :+ headers(); const rows = []; let index = 0;
	for (h of m.headers) {
		mounted.items[index].el.emit('click',{}); phases :+ headers(); index++;
		const child = m.menus[h.id]; const rect = [child.el.left + 0,child.el.top + 0,child.el.left + child.el.width,child.el.top + child.el.height];
		rows :+ rect; const positions = [];
		for (row of child.rows) { if (row.el.is_visible()) {
			const y = child.el.top + row.el.top - (row.entry.separator == true ? m.item_height / 2 : 0);
			positions :+ [rect[0] + 0,y+0,rect[2]+0,y+m.item_height];
		} }
		emit(h.id,positions);
	}
	mounted.clear_active(); phases :+ headers(); m.close('left_menu'); phases :+ headers();
	test.assert(#sizeof(rows)==9); emit('menus',rows); emit('headers',phases);
	const flags = [];
	const bind = #include('../default/ui/parts/game/menu/map_grid');
	const world = {get_player:() => {return {id:0};},get_known_tiles:(slot,visible) => { return [2,3]; }};
	const g = {map_grid:(known,regular,ocean,bases) => { flags :+ [regular,bases]; }};
	const grid_p = {}; grid_p.root=v.root; grid_p.game=world; grid_p.glsmac=g;
	world.on=(event,listener) => {return 0;}; world.off=(event,id) => {};
	const grid = bind(grid_p);
	for (which of ['regular','bases','regular','bases']) { grid.toggle(which); }
	emit('grid',flags); f.retire();
});
behavior.scenario('World and setup layout policy across the two observed viewports',() => {
	const policy = (method,arg) => { return #js_call('ui/world-layout',method,arg); };
	for (dims of [[1024,768],[800,600]]) {
		const view = {width:dims[0],height:dims[1]};
		const tag = #to_string(dims[0]);
		for (method of ['hudButtons','citizenChooser','fileSelector','loadSummary','identityLayout','reportLayout']) { emit(method+tag,policy(method,view)); }
		for (role of [false,true]) { emit('multi'+tag+#to_string(role),policy('multiplayer',{width:dims[0],role:role})); }
		for (phase of ['planetfall','first-base-name','tour']) { emit(phase+tag,policy('openingLayout',view + {phase:phase})); }
	}
	const pitches = test.map_pitches([]); const pitch = pitches[0]; const steps = test.map_view_steps(1024,768,pitch);
	const half_x = pitch / 2; const half_y = pitch / 4;
	emit('projection',{half:[half_x,half_y],steps:steps});
	for (let i=0;i<30;i++) { emit('pod'+#to_string(i),policy('podOrigin',{frame:i,x:steps[0]*half_x,y:steps[1]*half_y})); }
	test.assert(policy('podOrigin',{frame:1,x:0,y:0}).x == 110);
});

behavior.scenario('Painted world anchor entities follow a real east step',() => {
	const f = setup(); const g = f.game; f.enable_movement();
	const units = g.um.get_units(); const actor = units[0];
	const data = {}; data.unit = actor; data.tile = g.tm.get_tile(21,67);
	g.event('move_unit',data); f.process_events(); test.assert(actor.get_tile().is_locked());
	f.finish_unit_move(actor.id); f.process_events(); emit('east',locations.entities(g)); f.retire();
});
emit('city1024',#js_call('ui/city-layout','layout',{width:1024,height:768}));
behavior.scenario('Base Operations selection and Escape use the mounted report',() => {
	const f = #include('./_base_operations_fixture')();
	const snapshot = () => {
		const open = f.popup.is_shown(); const out = {visible:open};
		if (open) {
			out.title = f.report.header.text + ''; out.selected = f.controller.session.selected != null;
			out.border = f.row().el.border + ''; out.city = f.row().name.text + ''; out.project = #uppercase(f.row().project.text);
		}
		return out;
	};
	const checkpoints = []; checkpoints :+ snapshot(); f.open_menu(); checkpoints :+ snapshot();
	f.row().el.emit('click',{}); checkpoints :+ snapshot(); f.escape(); checkpoints :+ snapshot();
	test.assert(!f.popup.is_shown()); emit('reportStates',checkpoints);
	#include('./_landing_location_replay').city(f,emit); f.native.retire();
});
behavior.scenario('Mounted title, setup and rules rows follow key focus',() => {
	const run = #include('./_sliding_layout_replay');
	run(800,600,emit); run(1024,768,emit);
});

behavior.scenario('Classic faction selection retains the highlighted leader through name entry and Escape',() => {
	const fixture = #include('./_faction_controls_fixture'); const f = fixture.create();
	f.m.ui = f.view.ui; f.m.glsmac.config['ui-edition'] = 'classic'; fixture.show(f.m);
	const capture = (name) => {
		const windows = f.view.live('window'); const w = windows[0];
		const focus = []; let ordinal = -1; let active = -1;
		for (b of f.view.live('button')) {
			for (cls of #split(b.class,' ')) {
				if (cls == 'faction-row') { ordinal++; }
				if (cls == 'faction-row-active') { focus :+ #uppercase(b.text); active = ordinal + 0; }
			}
		}
		const fields = f.view.live('input');
		const left = f.view.ui.get_width() - w.right - w.width; const top = f.view.ui.get_height() - w.bottom - w.height;
		emit(name,{selected:focus,selected_index:active,value:#sizeof(fields) == 1 ? #uppercase(fields[0].value) : '',bounds:[left,top,left+w.width,top+w.height]});
	};
	capture('gaian'); fixture.click(f,'faction-row',1); capture('hive'); fixture.click(f,'faction-row',0); capture('gaian-up');
	f.view.find('button','text','OK').emit('click',{}); capture('identity-name');
	f.view.find('button','text','Cancel').emit('click',{}); capture('gaian-back');
	f.view.root.remove();
});

behavior.scenario('Pod frames finish before the first base name editor opens',() => { #include('./_landing_location_replay').pod(emit); });
