const behavior = #include('./_behavior');
const rehome = #include('../default/game/event/set_unit_home');
const edit = #include('../default/game/event/edit_unit_home');
const convoy = #include('../default/game/event/unit_convoy');
const crawler = #include('../default/game/crawler');

const command = (f, caller, data) => {
	const e = {caller:caller}; e.data = data; e.game = f.game; return e;
};
const apply = (f, handler, event) => {
	const reason = handler.validate(event);
	test.assert(!#is_defined(reason), #is_defined(reason) ? reason : 'Command accepted');
	f.with_write(() => { event.applied = handler.apply(event); });
};
const spawn = (f, def, tile) => {
	let unit = null;
	f.with_write(() => {
		const data = {def:def,health:1.0,morale:2}; data.owner = f.owner; data.tile = tile;
		unit = f.game.um.spawn_unit(data);
	});
	return unit;
};
const assign = (f, unit, base) => {
	const e = command(f, unit.owner, {unit_id:unit.id,previous:unit.get_home_base_id(),turn:f.game.get_turn(),base_id:base.id});
	apply(f,rehome,e); return e;
};
const sample = (id, base) => {
	const report = base.get_unit_support();
	#print('SUPPORT_SAMPLE ' + id + ' ' + #to_string(#sizeof(report.units)) + ' ' + #to_string(report.minerals) + ' ' + #to_string(#sizeof(base.get_tile().get_units())));
};
behavior.scenario('Set Home Base transfers the same stationed Scout without spending minerals or movement', () => {
	const f = test.founding_fixture(); f.enable_economy(); f.enable_movement(); f.add_snapshot_base(2,0);
	const other = f.tile_at(2,0).get_base(); const scout = spawn(f,'Scout', f.base.get_tile());
	assign(f,scout,f.base);
	test.assert(#sizeof(f.base.get_unit_support().units) == 1 && f.base.get_unit_support().minerals == 0);
	const before = f.base.get_production(); const other_before = other.get_production();
	f.with_write(() => { scout.move_to_tile(other.get_tile(), () => {}); }); f.finish_unit_move(scout.id);
	test.assert(scout.get_home_base_id() == f.base.id && #sizeof(other.get_unit_support().units) == 0);
	sample('target-before-support',other); sample('source-before-support',f.base);
	const moves = scout.movement + 0.0;
	assign(f,scout,other); sample('target-after-support',other); sample('source-after-support',f.base);
	test.assert(scout.get_tile() == other.get_tile() && scout.movement == moves);
	test.assert(scout.get_home_base_id() == other.id && #sizeof(other.get_unit_support().units) == 1 && #sizeof(f.base.get_unit_support().units) == 0);
	test.assert(other.get_unit_support().minerals == 0 && f.base.get_unit_support().minerals == 0 && f.base.get_production() == before && other.get_production() == other_before);
	const clear = command(f,0,{unit_id:scout.id,turn:f.game.get_turn(),previous:other.id,base_id:0});
	apply(f,edit,clear); test.assert(#sizeof(other.get_unit_support().units) == 0 && scout.get_home_base_id() == 0);
	f.with_write(() => { edit.rollback(clear); });
	test.assert(scout.get_home_base_id() == other.id && f.unit_order_codec_probe(scout.id).roundtrip);
});
behavior.scenario('Unit support charges excess home commitments while stationed Police need no home', () => {
	const f = test.founding_fixture();
	for (let i = 0; i < 3; i++) { const scout = spawn(f,'Scout',f.base.get_tile()); assign(f,scout,f.base); }
	const report = f.base.get_unit_support();
	test.assert(#sizeof(report.units) == 3 && report.minerals == 1);
	test.assert(report.police == 1 && report.suppression == 1);
	const slot = (f.owner.id + 1) * 64;
	const design = {slot:slot,chassis:0,weapon:0,armor:0,reactor:1,ability1:16,ability2:22,rows:2,name:'Clean Police',prototyped:true,obsolete:false};
	const template = 'WORKSHOP_' + #to_string(slot) + '/0/0/0/1/16/22';
	f.with_write(() => {
		f.owner.set_workshop({faction:f.owner.id + 1,autoDesign:false,autoPrune:false,knownWeapons:[],knownArmor:[],knownChassis:[],designs:[design]});
		f.game.um.define_unit(template,{name:'Clean Police',morale:'SYNTHETIC',type:'static',movement_type:'land',movement_per_turn:1,
			combat:{kind:'conventional',offense:1,defense:1,reactor:1},render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
	});
	const clean = spawn(f,template,f.base.get_tile()); assign(f,clean,f.base);
	const enhanced = f.base.get_unit_support();
	test.assert(#sizeof(enhanced.units) == 4 && enhanced.minerals == report.minerals);
	test.assert(enhanced.police == 1 && enhanced.suppression == 2);
});
const define_crawler = (f) => {
	f.with_write(() => {
		f.game.um.define_unit('SupplyCrawler',{name:'Supply Crawler',morale:'SYNTHETIC',type:'static',movement_type:'land',movement_per_turn:1,
			combat:{kind:'civilian',offense:0,defense:1,reactor:1},render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
	});
};
behavior.scenario('Bound and independent Crawlers convoy exactly one tile resource and cancel on movement', () => {
	for (spec of [{resource:'NUTRIENTS',home:false}, {resource:'NUTRIENTS',home:true}, {resource:'MINERALS',home:true}, {resource:'ENERGY',home:true}]) {
		const f = test.founding_fixture(); f.enable_economy(); f.enable_movement(); const tile = f.tile_at(2,0);
		define_crawler(f);
		f.game.tm.on('get_tile_resources',(e) => { return {NUTRIENTS:3,MINERALS:3,ENERGY:1}; });
		const unit = spawn(f,'SupplyCrawler',f.base.get_tile());
		if (spec.home) { assign(f,unit,f.base); }
		f.with_write(() => { unit.move_to_tile(tile,() => {}); }); f.finish_unit_move(unit.id);
		if (spec.resource == 'ENERGY') {
			f.add_worker(0); const pops = f.base.get_pops(); const pop = pops[0];
			f.with_write(() => { pop.set('worked_tile',tile); tile.set('working_pop',pop); f.base.add_worked_tile(tile); });
			test.assert(f.base.is_tile_worked(tile));
		}
		const e = command(f,unit.owner,{unit_id:unit.id,turn:f.game.get_turn(),x:tile.x,y:tile.y,resource:spec.resource});
		apply(f,convoy,e);
		test.assert(unit.get_order() == 'CONVOY_' + spec.resource && unit.movement == 0.0 && !unit.needs_orders());
		const delta = {NUTRIENTS:0,MINERALS:0,ENERGY:0}; crawler.intake(f.base,delta);
		test.assert(delta.NUTRIENTS == (spec.home && spec.resource == 'NUTRIENTS' ? 3 : 0));
		test.assert(delta.MINERALS == (spec.home && spec.resource == 'MINERALS' ? 3 : 0));
		test.assert(delta.ENERGY == (spec.home && spec.resource == 'ENERGY' ? 1 : 0));
		#print('CRAWLER_POST ' + spec.resource + ' ' + #to_string(spec.home) + ' ' + #to_string(delta.NUTRIENTS) + ' ' + #to_string(delta.MINERALS));
		test.assert(f.unit_order_codec_probe(unit.id).roundtrip);
		f.with_write(() => { unit.movement = 1.0; unit.move_to_tile(f.base.get_tile(),() => {}); }); f.finish_unit_move(unit.id);
		const after = {NUTRIENTS:0,MINERALS:0,ENERGY:0}; crawler.intake(f.base,after);
		test.assert(unit.get_order() == 'NO_ORDERS' && after == {NUTRIENTS:0,MINERALS:0,ENERGY:0});
	}
});
behavior.scenario('Offline computer moves two edges then chooses the live resource at the destination', () => {
	for (resource of ['NUTRIENTS','MINERALS']) {
		const f = test.selection_fixture('Capital',12); f.enable_economy(); f.enable_movement(); f.configure('flat_arid_world');
		define_crawler(f); f.set_owner_role('computer');
		let mined = false;
		f.game.tm.on('get_tile_resources',(e) => {
			const best = e.tile.x == 6 && e.tile.y == 2;
			return {NUTRIENTS:best && !mined ? 3 : 1, MINERALS:best && mined ? 3 : 1, ENERGY:0};
		});
		const unit = spawn(f,'SupplyCrawler',f.base.get_tile());
		const policy = #include('../default/game/computer_crawler');
		for (turn of [2,3,4]) {
			f.set_turn(turn);
			const actor = f.game.um.get_unit(unit.id);
			f.with_write(() => { actor.moved_this_turn = false; actor.movement = 1.0; });
			if (turn == 4) { mined = resource == 'MINERALS'; }
			const plan = policy.plan(f.game,f.game.um.get_unit(unit.id));
			test.assert(plan != null);
			const e = command(f,0,{unit_id:unit.id,turn:turn,x:plan.x,y:plan.y,resource:plan.resource});
			const reason = policy.validate(e);
			test.assert(!#is_defined(reason), #is_defined(reason) ? reason : 'Computer may act');
			f.with_write(() => { e.resolved = policy.resolve(e); e.applied = policy.apply(e); });
			if (turn < 4) { f.finish_unit_move(unit.id); }
			const live = f.game.um.get_unit(unit.id);
			#print('CRAWLER_ROUTE ' + resource + ' ' + #to_string(turn) + ' ' + #to_string(live.get_tile().x) + ' ' + #to_string(live.get_tile().y) + ' ' + #to_string(live.movement) + ' ' + live.get_order());
			test.assert(live.get_tile().x == (turn == 2 ? 4 : 6) && live.get_tile().y == 2 && live.movement == 0.0);
			test.assert(live.get_order() == (turn == 4 ? 'CONVOY_' + resource : 'NO_ORDERS'));
		}
	}
});
behavior.scenario('Being attacked interrupts a convoy and casualty undo restores both its resource and home', () => {
	const native = #include('./_combat_native_fixture');
	const fixture = native.create(); const f = fixture.f;
	define_crawler(f);
	let defender = null; let home = null;
	f.with_write(() => {
		home = f.game.bm.spawn_base(f.game.get_player(0),f.tile_at(0,2),{});
		defender = f.game.um.spawn_unit({def:'SupplyCrawler',health:1.0,morale:2,owner:f.game.get_player(0),tile:f.tile_at(2,0)});
		defender.set_terraform_home(home.id); defender.set_order('CONVOY_MINERALS');
	});
	fixture.defender_id = defender.id + 0;
	const controller = native.event(fixture, []);
	const e = controller.event; const attack = #include('../default/game/event/attack_unit');
	e.resolved = {sequence:[[true,1.0]],attacker_dead:false,defender_dead:true};
	test.assert(!#is_defined(attack.validate(e)));
	f.with_write(() => { e.applied = attack.apply(e); });
	test.assert(defender.get_order() == 'NO_ORDERS');
	for (animation of controller.state.animations) { f.with_write(() => { animation.oncomplete(); }); }
	test.assert(!f.game.um.has_unit(fixture.defender_id));
	f.with_write(() => { attack.rollback(e); });
	const restored = f.game.um.get_unit(fixture.defender_id);
	test.assert(restored.get_order() == 'CONVOY_MINERALS' && restored.get_home_base_id() == home.id && restored.health == 1.0);
});
behavior.scenario('Scenario Edit Unit Home chooses and rereads the Scout home and city support menu', () => {
	const f = test.selection_fixture('Gaia\'s Landing',12); f.enable_economy();
	const scout = spawn(f,'Scout',f.base.get_tile());
	const mocks = #include('./_ui_mocks'); const display = mocks.display();
	const game = mocks.events();
	game.get_um = f.game.get_um; game.get_bm = f.game.get_bm; game.get_turn = f.game.get_turn; game.get_player = f.game.get_player;
	game.is_master = f.game.is_master; game.um = f.game.um;
	game.event = (name, data) => {
		const e = command(f,0,data); test.assert(name == 'edit_unit_home'); apply(f,edit,e);
	};
	const edit_entry = {label:'Edit Unit...'};
	const menu = {headers:[{source:'SCENARIO',entries:[edit_entry]}],selected_unit_id:scout.id + 0,close_all:() => {},scenario_editor_enabled:() => { return true; }};
	menu.game = game;
	const popup = #include('../default/ui/parts/game/popup/popup');
	const p = {modules:{bottom_bar:{height:256}}}; p.modules.menu = menu; p.modules.popup = popup;
	p.ui = display.ui; p.game = game; p.body = display.root;
	display.ui.get_height = () => { return 768; };
	popup.available_popups = ['unit_logistics']; popup.no_sliding = true; popup.init(p);
	#include('../default/ui/parts/game/menu/unit_logistics')(menu,p);
	const dialog = popup.popup_defs.unit_logistics;
	const roster = #include('../default/ui/parts/game/popup/base_screen/bottom_bar/support'); roster.init(p);
	const choose = (index, confirm) => {
		menu.headers[0].entries[0].open(); test.assert(dialog.editor);
		dialog.body.children[0].emit('click',{});
		test.assert(dialog.title.text == 'Select Home Base' && dialog.choices[0].value == 0 && dialog.choices[1].value == f.base.id);
		const previously_assigned = scout.get_home_base_id() != 0;
		#print('EDITOR_HOME ' + #json_text_exact([#uppercase(dialog.choices[0].label),#uppercase(dialog.choices[1].label),dialog.selected + 0]));
		test.assert(dialog.selected == (previously_assigned ? 1 : 0));
		dialog.body.children[index].emit('click',{});
		popup.popup.el.emit('keydown',{code:confirm ? 'ENTER' : 'ESCAPE',modifiers:{}});
	};
	roster.set({base:f.base}); #print('EDITOR_ROSTER ' + #to_string(#sizeof(roster.body.children))); test.assert(#sizeof(roster.body.children) == 0);
	choose(1,true);
	roster.set({base:f.base}); #print('EDITOR_ROSTER ' + #to_string(#sizeof(roster.body.children))); test.assert(#sizeof(roster.body.children) == 1 && scout.get_home_base_id() == f.base.id);
	roster.body.children[0].children[1].emit('click',{});
	const labels = []; for (el of roster.context.children) { if (el.kind == 'button') { labels :+ el.text + ''; } }
	#print('ROSTER_MENU ' + #json_text_exact(labels));
	test.assert(labels == ['Activate Unit','Edit Unit','Sleep / Board Transport','Hold','Disband']);
	roster.context.emit('keydown',{code:'ESCAPE',modifiers:{}});
	test.assert(roster.context == null && #sizeof(roster.body.children) == 1);
	choose(0,true);
	roster.set({base:f.base}); #print('EDITOR_ROSTER ' + #to_string(#sizeof(roster.body.children))); test.assert(#sizeof(roster.body.children) == 0 && scout.get_home_base_id() == 0);
	choose(1,false); test.assert(scout.get_home_base_id() == 0);
});
behavior.scenario('Stock faction UNIT 5 and technology declarations publish the starting Crawler and build recipe', () => {
	const f = test.natural_startup_fixture(16,16,'flat-arid');
	const sources = #include('./_startup_faction_sources_fixture')({});
	const declarations = #split(sources.sources['gaians.txt'],'\n'); declarations[2] = declarations[2] + ',UNIT,5';
	let faction = ''; for (line of declarations) { faction += line + '\n'; }
	sources.sources['gaians.txt'] = faction; sources.reload();
	const raw = #include('./_startup_unit_rules_fixture').source;
	let source = '';
	for (line of #split(raw,'\n')) {
		if (line == '#CHASSIS') {
			for (i of [3,4]) { source += 'Reserved,Infantry,Gun,Scout,3,0,0,None,-1,00000000000000000000000000\n'; }
			source += 'Freight Supply,Infantry,Supply,Scout,10,3,0,Ecology,-1,00000000000000000000000000\n';
		}
		if (line == '#DEFENSES') {
			for (let i = 3; i < 20; i++) { source += 'Reserved ' + #to_string(i) + ',Unused ' + #to_string(i) + ',0,0,1,-1,None\n'; }
			source += 'Supply Transport,Supply,0,10,8,-1,Ecology\n';
		}
		source += (line == '3' ? '6' : line) + '\n';
	}
	sources.unit_document = test.parse_smac_text(source,'rules');
	#include('./_natural_startup_mechanics')(f,sources);
	f.initialize_isolated_player('GAIANS','Citizen'); f.start_world();
	const units = f.game.um.get_units_of_type('SupplyCrawler'); test.assert(#sizeof(units) == 1);
	const actor = units[0]; const owner = f.game.get_player();
	test.assert(actor.can_convoy && actor.get_def().name == 'Freight Supply' && actor.owner == owner.id && actor.get_home_base_id() == 0);
	test.assert(actor.get_tile().get_base() != null && actor.get_order() == 'NO_ORDERS');
	let recipe = null; for (choice of owner.get_production_choices()) { if (choice.id == 'SUPPLY_CRAWLER') { recipe = choice; } }
	test.assert(recipe != null && recipe.name == 'Freight Supply');
});
