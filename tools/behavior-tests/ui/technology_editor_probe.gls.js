const behavior = #include('./_behavior');
behavior.scenario('confirmed inventory edits and faction selection', () => {
	const f = test.natural_startup_fixture(16, 16, 'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'], 'Citizen');
	f.configure_declared_world(); game.event('complete_turn', {}); f.process_events();
	const definitions = []; const none = 0 - 1; const disabled = 0 - 2;
	f.with_write(() => {
		for (let id = 0; id < 89; id++) {
			const shown = id == 3 || id == 6;
			const prereqs = shown ? [none,none] : [disabled,disabled];
			const name = id == 3 ? 'Applied Physics' : (id == 6 ? 'Centauri Ecology' : 'Unavailable');
			game.technologies.set(id,prereqs,id == 6 ? 2 : 0,[0,0,0,0]);
			definitions :+ {id:id + 0,name:name,prerequisites:prereqs};
		}
	});
	game.set('technology_rules',definitions);
	const display = #include('./_ui_mocks').display(); const popup = #include('../default/ui/parts/game/popup/technology_editor');
	const body = display.root.panel({}); const header = display.root.text({}); let open = false;
	const manager = {popups:{},is_shown:() => { return open; },show:(id) => { open = true; popup.on_show(); }};
	const pp = {modules:{menu:{scenario_editor_enabled:() => { return true; }}},create:(title,w,h,render) => {
		render(body,(answer) => { open = false; popup.on_hide(); }); const data = {}; data.el = body; data.header_text = header; return data;
	}};
	pp.ui = display.ui; pp.game = game;
	manager.popups.technology_editor = popup.init(pp); popup.attach(pp,manager);
	const click = (text) => {
		for (node of body.children) { if (node.kind == 'button' && node.text == text) { node.emit('click',{}); return; } }
		throw Error('Missing editor control ' + text);
	};
	const phases = [];
	const record = () => {
		const rows = {}; let id = '';
		for (node of body.children) {
			if (node.kind == 'button' && node.left == 8 && node.height == 16) { id = #uppercase(node.text); }
			if (node.kind == 'button' && node.left == 646) { rows[id] = #uppercase(node.text); }
		}
		phases :+ rows;
	};
	test.assert(display.root.emit('keydown',{code:'F2',modifiers:{ctrl:true}})); record();
	click('Player'); click('HIVE'); click('Cancel'); record();
	click('Player'); click('HIVE'); click('OK'); record();
	click('Player'); click('GAIANS'); click('OK'); record();
	click('Applied Physics'); click('Toggle'); f.process_events(); test.assert(popup.mode == 'breakthrough');
	click('OK'); record(); click('Done'); test.assert(popup.open()); record();
	click('Applied Physics'); click('Toggle'); f.process_events(); record();
	click('Done'); test.assert(popup.open()); record(); click('Done');
	test.assert(!open && !game.technologies.has_tech(3,1) && game.technologies.has_tech(6,1));
	#print('DISCOVERY_STATE|' + #json_text_exact(phases));
});
