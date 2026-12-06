const behavior = #include('./_behavior');
const fixture = #include('./_base_operations_fixture');
const cases = [];
const scenario = (name,run) => { cases :+ {name:name,run:run}; };
const record = (route,id,values) => { #print('CLASSIC_CITY ' + #json_text_exact([route,id,values])); };
const button = (f,label) => {
	let found = null; for (b of f.view.live('button')) { if (b.text == label) { found = b; } }
	if (found != null) { return found; }
	throw Error('Missing button ' + label);
};
const click = (f,label) => { button(f,label).emit('click',{}); };
const catalogue = () => {
	return test.parse_smac_text('#FACILITIES\nRecycling Tanks,4,0,Token10\nThe Human Genome Project,20,0,Token10\nThe Weather Paradigm,20,0,None\n#END\n','rules');
};
const send = (f,name,data) => {
	const e = {caller:0}; e.game = f.game; e.data = data;
	const handler = #include('../default/game/event/' + name);
	const reason = handler.validate(e); if (#is_defined(reason)) { throw Error(name + ': ' + reason); }
	f.native.with_write(() => { e.applied = handler.apply(e); });
	return e.applied;
};
const city_record = (f,route,id) => {
	const city = f.base; const production = city.get_production();
	const result = {project:production.choice_id + '',minerals:production.minerals + 0,queue:city.get_production_queue(),
		city:#uppercase(city.name),governor:city.get_governor().flags >= 128,year:f.game.get_year(),population:city.get_size(),
		stationed:#sizeof(city.get_tile().get_units()),supported:#sizeof(city.get_unit_support().units),facilities:[],cost:0};
	for (item of city.get_production_choices(true)) { if (item.id == production.choice_id) { result.cost = item.cost + 0; } }
	for (facility of city.get_facilities(true)) { result.facilities :+ #uppercase(facility.name); }
	record(route,id,result);
};
const queue_route = (route) => {
	scenario(route,() => {
		const f = fixture(false,true,catalogue());
		const city = f.base; const owner = city.get_owner(); const game = f.game;
		game.get_settings().global.map.preset_level = 2;
		const set_stock = (stock) => { send(f,'edit_city',{base_id:city.id + 0,production:city.get_production(),size:city.get_size(),turn:game.get_turn(),kind:'minerals',value:stock}); };
		const tech = (owned) => { send(f,'edit_technology',{player_id:owner.id + 0,target_id:10,owned:owned,turn:game.get_turn()}); };
		f.native.with_write(() => {
			game.technologies.set(10,[(0 - 1),(0 - 1)],0,[0,0,0,0]);
			city.select_production('SCOUT_PATROL');
			city.set_governor(owner.id,game.get_turn(),8,262136);
		});
		set_stock(11);
		const pod = route == 'queue-turn'; const revoked = route == 'queue-tech-invalidation';
		if (!pod) {
			tech(false);
			test.assert(game.technologies.has_tech(10,owner.id + 1));
		}
		const open = () => {
			const choices = city.get_production_choices(false);
			#include('../default/ui/parts/game/popup/base_screen/queue')(f.p,city,choices,() => { return true; },() => {});
		};
		const insert = (label) => { click(f,label); click(f,'INSERT'); f.flush(); };
		open(); insert(pod ? 'COLONY POD' : 'RECYCLING TANKS');
		city_record(f,route,pod ? 'colony-pod-inserted' : 'tanks-inserted');
		insert('FORMERS'); city_record(f,route,pod ? 'two-waiting' : 'facility-and-unit-waiting'); click(f,'OK');
		city_record(f,route,pod ? 'queued-city-ready' : 'waiting-cities');
		if (revoked) {
			tech(true); city_record(f,route,'waiting-after-revocation'); open();
			const cards = [];
			for (b of f.view.live('button')) { if (b.width == 132 && b.height == 105 && b.text != '') { cards :+ (b.text + ''); } }
			record(route,'unavailable-in-picker',{cards:cards,queue:city.get_production_queue()});
			click(f,'CANCEL'); city_record(f,route,'picker-cancel');
		}
		city_record(f,route,pod ? 'queued-report-ready' : (revoked ? 'stock-before-turn' : 'scout-report'));
		const feed = {modules:{}}; feed.modules.menu = f.p.modules.menu; feed.game = f.events;
		let notice = ''; let model = null; feed.process_message = (line) => { notice = #uppercase(line); };
		feed.modules.popup = {set:(name,value) => { model = value; },show:(name) => {},clear:() => {}};
		#include('../default/ui/parts/game/city_production_report')(feed);
		game.on('city_production_built',(e) => { if (e.base_id == city.id) { f.events.emit('city_production_built',e); } });
		const process = (turn) => { f.native.with_write(() => { game.advance_turn(turn); }); };
		process(2); record(route,pod ? 'scout-completed' : (revoked ? 'scout-done-after-revocation' : 'scout-finished'),{notice:notice});
		city_record(f,route,pod ? 'promoted-city' : (revoked ? 'formers-active' : 'promoted-tanks-city'));
		city_record(f,route,pod ? 'promoted-report' : (revoked ? 'formers-at-two' : 'promoted-tanks-report'));
		if (!pod && !revoked) {
			set_stock(41); city_record(f,route,'facility-ready-report'); const before = city.get_intake();
			process(3); const after = city.get_intake();
			record(route,'tanks-complete-popup',{notice:notice,choices:model.rows,hide:model.buttons[1].label,ok:model.buttons[0].label,title:model.title});
			model.buttons[0].run(0); test.assert(model.id == 'facility_article'); record(route,'facility-archive-detail',{button:#uppercase(model.buttons[0].label)});
			model.buttons[0].run(0); test.assert(model.id == 'facility_archives'); record(route,'facility-archives',{button:#uppercase(model.buttons[0].label)});
			model.buttons[0].run(0); test.assert(model.base == city);
			city_record(f,route,'installed-city'); city_record(f,route,'formers-report');
			record(route,'installed-support',{intake_changes:{energy:after.ENERGY-before.ENERGY,nutrients:after.NUTRIENTS-before.NUTRIENTS,minerals:after.MINERALS-before.MINERALS}});
		}
		f.view.root.remove();
	});
};
queue_route('queue-turn'); queue_route('queue-tech-invalidation'); queue_route('queued-facility');

scenario('Military Command Nexus',() => {
	const f = fixture(false,true); const route = 'military-nexus';
	f.p.modules.headquarters.open(5); const report = f.popup.popup_def;
	const rows = () => {
		const result = [];
		for (b of f.view.live('button')) {
			if (b.width == 638 && b.height == 41) {
				const name = b.children[0].text; const counts = b.children[1].text; const role = b.children[2].text;
				result :+ {name:name + '',counts:counts + '',role:role + '',selected:b.active};
			}
		}
		return result;
	};
	const sample = (id) => {
		const filters = [];
		for (name of ['Land Units','Naval Units','Air Units','Non-Combat Units','All Units']) {
			const b = button(f,name); let tally = '';
			for (node of report.panes.left.children) { if (node.kind == 'text' && node.top == b.top && node.left == 197) { tally = node.text + ''; } }
			filters :+ [#uppercase(name),b.active,tally];
		}
		record(route,id,{rows:rows(),filters:filters,title:report.header.text + ''});
	};
	const scout = () => { for (b of f.view.live('button')) { if (b.width == 638 && b.height == 41 && b.children[0].text == 'SCOUT PATROL') { b.emit('click',{}); return; } } throw Error('Missing Scout Patrol'); };
	sample('nexus-open'); scout(); sample('scout-selected');
	for (step of [['Land Units','land-filter'],['Naval Units','naval-filter'],['Air Units','air-filter'],['Non-Combat Units','non-combat-filter'],['All Units','all-restored'],['Select All','select-all'],['Cancel Orders','cancel-ready-orders']]) {
		click(f,step[0]); sample(step[1]);
	}
	scout(); scout(); sample('scout-double-click');
	test.assert(#sizeof(f.requests) == 0); click(f,'Close'); f.flush(); test.assert(!f.popup.is_shown());
	const battle_loss = #include('../default/game/event/despawn_unit');
	const lost = #include('../default/game/military_losses');
	let unit = null; for (garrison of f.base.get_tile().get_units()) { unit = garrison; break; }
	const owner = unit.owner + 0; const definition = unit.get_def().id + '';
	const event = {caller:0,data:{}}; event.game = f.game; event.data.unit = unit;
	f.native.with_write(() => { unit.health = 0.0; event.applied = battle_loss.apply(event); });
	test.assert(lost.count(f.game,owner,definition) == 1);
	test.assert(f.game.save_game('NEXUS') == 'NEXUS.SAV');
	f.native.with_write(() => { battle_loss.rollback(event); });
	test.assert(lost.count(f.game,owner,definition) == 0); f.view.root.remove();
	f.native.load_playable_world('NEXUS'); test.assert(lost.count(f.native.game,owner,definition) == 1);
});
scenario('Project Reports and Satellite Survey',() => {
	const f = fixture(false,true,catalogue()); const route = 'project-orbital-reports';
	f.p.modules.headquarters.open(3); const report = f.popup.popup_def;
	const project = (id) => {
		const rows = [];
		for (b of f.view.live('button')) {
			if (b.width == 318 && b.height == 54) { rows :+ [b.children[0].text + '',b.children[1].text + '',b.children[2].text + '',b.active]; }
		}
		let lines = 0; for (node of report.panes.left.children) { if (node.kind == 'text' && node.left == 7) { lines++; } }
		let marker = false; for (node of f.view.live('panel')) { if (node.border == 'rgb(224,40,40),1') { marker = true; } }
		record(route,id,{title:report.header.text + '',rows:rows,lines:lines,marker:marker});
	};
	const satellite = (id) => {
		const d = {title:report.header.text + '',tabs:[button(f,'Satellite Summary').active,button(f,'Orbital Attack View').active]};
		if (d.tabs[0]) { d.prerequisite = #uppercase(f.view.find('text','text','Orbital Spaceflight not yet achieved.').text); }
		else {
			d.targets = [report.panes.left.children[0].text + '',report.panes.right.children[0].text + ''];
			let globe = null; for (node of f.view.live('panel')) { if (node.width == 114 && node.height == 114) { globe = node; } }
			test.assert(globe != null && #sizeof(globe.children) > 0);
			d.globe = [globe.width,globe.height];
		}
		record(route,id,d);
	};
	project('empty-projects'); click(f,'Orb'); satellite('satellite-summary'); click(f,'Orbital Attack View'); satellite('orbital-attack-view');
	report.panes.left.emit('click',{}); satellite('empty-faction-target'); report.panes.right.emit('click',{}); satellite('empty-satellite-target');
	click(f,'Satellite Summary'); satellite('satellite-summary-restored'); click(f,'Close'); f.flush();
	const selection = {choice_id:'WEATHER_PARADIGM'}; selection.base = f.base; send(f,'set_base_production',selection);
	f.p.modules.headquarters.open(3); project('weather-building');
	for (b of f.view.live('button')) { if (b.width == 318 && b.height == 54) { b.emit('click',{}); break; } }
	project('weather-selected'); click(f,'Orb'); satellite('satellite-after-building'); click(f,'SP'); project('weather-report-restored'); f.view.root.remove();
});
scenario('Governor single base and selected bases',() => {
	const f = fixture(); const route = 'governor-base-scope';
	let tile = null; for (near of f.base.get_tile().get_surrounding_tiles()) { if (tile == null && near.get_base() == null && !near.is_water) { tile = near; } }
	f.native.with_write(() => {
		const grove = f.game.bm.spawn_base(f.game.get_player(),tile,{name:'Test Grove',facilities:[]});
		grove.create_pop({type:'DOCTOR'}); grove.select_production('SCOUT_PATROL');
	});
	f.open_menu();
	const read = (id) => {
		const settings = f.report.settings; const rows = [];
		for (row of f.report.rows) {
			rows :+ {city:#uppercase(row.name.text),project:#uppercase(row.project.text),selected:row.el.border == 'rgb(0,235,0),1',
				governor:f.controller.resolve(row.id).get_governor().flags >= 128};
		}
		const output = {rows:rows};
		if (settings != null) {
			let title = '';
			for (w of f.view.live('window')) { if (w.width == 670 && w.height == 493) { title = #uppercase(w.children[0].text); } }
			output.settings = [title,settings.rows[0].active];
		}
		record(route,id,output);
	};
	const apply = () => { f.report.settings.ok.emit('click',{}); f.flush(); f.controller.refresh(); };
	const open = () => { f.report.advanced.emit('click',{}); };
	const toggle = () => { f.report.settings.rows[0].emit('click',{}); };
	read('starting-report'); f.report.rows[1].el.emit('click',{}); read('scope-test-grove');
	open(); read('single-settings'); toggle(); read('single-off-draft'); apply(); read('single-off-applied');
	f.report.rows[1].el.emit('click',{}); read('reselect-test-grove'); f.report.all.emit('click',{}); read('select-all');
	open(); read('both-settings-shows-gaia'); toggle(); read('both-off-draft'); apply(); read('both-off-applied');
	open(); read('both-off-reread'); toggle(); read('both-on-draft'); apply(); read('both-on-applied');
	f.report.rows[0].el.emit('click',{}); read('focus-gaia-only'); open(); read('gaia-active-reread');
	f.report.settings.cancel.emit('click',{}); read('gaia-reread-closed');
	f.report.rows[1].el.emit('click',{}); read('focus-test-grove-only'); open(); read('test-grove-active-reread');
	f.report.settings.cancel.emit('click',{}); read('test-grove-reread-closed'); f.view.root.remove();
});
scenario('Base Locator Zoom before and after Advanced Preferences',() => {
	const f = fixture(false,true); const route = 'base-locator-preference';
	const pref = f.popup.popup_defs.preferences;
	let camera_tile = null;
	f.events.center_tile = (tile) => { camera_tile = tile; };
	const prefs = (page) => { f.popup.set('preferences',page); f.popup.show('preferences'); };
	const options = (id) => {
		const checks = [];
		for (item of pref.body.children) { if (item.kind == 'button' && item.width == 18) { checks :+ (item.text == 'X'); } }
		record(route,id,{checks:checks});
	};
	const locator = (when) => {
		camera_tile = null;
		#include('../default/ui/parts/game/base_locator')(f.p);
		const dialog = f.popup.popup_defs.base_locator; const labels = [];
		for (item of dialog.body.children) { if (item.kind == 'button') { labels :+ #uppercase(item.text); } }
		const row = dialog.records[0];
		record(route,'locator-' + when,{buttons:labels,name:#uppercase(row.name),selected:dialog.selected == row.id});
		click(f,'Zoom'); f.flush(); test.assert(f.popup.popup.id == 'base_screen');
		record(route,'zoom-' + when,{city:#uppercase(f.management.base.name),project:f.management.base.get_production().choice_id + ''});
		f.escape(); test.assert(!f.popup.is_shown());
		test.assert(camera_tile == f.base.get_tile());
		record(route,'return-' + when,{centered_city:#uppercase(camera_tile.get_base().name),year:f.game.get_year()});
	};
	prefs('game'); options('basic-open'); click(f,'TUTORIAL MESSAGES.'); options('tutorial-off'); pref.save();
	locator('before'); prefs('advanced'); options('advanced-open'); click(f,'ZOOM-TO-BASE DOESN\'T RECENTER MAP.'); options('preference-enabled');
	pref.save(); prefs('advanced'); options('advanced-reopen'); f.escape(); locator('after'); f.view.root.remove();
});
behavior.group_staged(cases);
