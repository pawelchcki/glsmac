const behavior = #include('./_behavior');
behavior.scenario('protected recipient and both held Scouts survive a Hotseat save', () => {
	const f = test.natural_startup_fixture(16,16,'flat-arid');
	#include('./_natural_startup_mechanics')(f);
	const boot = f.game; boot.get_settings().local.network_type = 'hotseat';
	f.initialize_single_player('GAIANS','Citizen');
	f.start_world();
	const step = () => { f.game.event('complete_turn',{}); f.process_events(); f.iterate(); };
	const pass = (text,check) => {
		const game = f.game; return game.open_hotseat(game.get_player().id,game.get_turn(),text,check);
	};
	const scouts = () => {
		const items = [null,null];
		for (u of f.game.get_um().get_units()) {
			if (u.def == 'ScoutPatrol' && u.owner <= 1) { items[u.owner] = [u.owner,u.id,u.get_order(),u.get_tile().x,u.get_tile().y]; }
		}
		return items;
	};
	const hold = () => {
		const game = f.game;
		for (u of game.get_um().get_units()) {
			if (u.owner == game.get_player().id && u.def == 'ScoutPatrol') { game.event('unit_hold',{unit_id:u.id}); }
		}
		f.process_events();
	};
	const state = () => {
		const game = f.game; const s = game.hotseat_status();
		return [game.get_year(),s.seat,s.covered,s.first];
	};
	const key = 'synthetic local test';
	const checkpoint = (name) => { #print('HOTSEAT_STATE ' + #json_text_exact([name,state()])); };
	test.assert(f.game.hotseat_status().enabled && state() == [2101,0,true,true]);
	if (!boot.has_save('LOCAL')) {
		test.assert(!pass(key,'different') && pass(key,key)); hold(); step();
		test.assert(state() == [2101,1,true,true] && pass('','')); hold(); step();
		test.assert(state() == [2102,0,true,false]);
		checkpoint('protected-handoff');
		const display = #include('./_ui_mocks').display();
		const listener = display.ui.root.panel({});
		const ui_game = {game:boot,ui:display.ui,modules:{menu:{menus:{left_menu:{el:listener}}}}};
		let exited = false; ui_game.glsmac = {exit:() => { exited = true; }};
		#include('../default/ui/parts/game/hotseat')(ui_game);
		const find = (kind,text) => {
			for (node of display.nodes) {
				if (!node.removed && node.kind == kind && (text == null || node.text == text)) { return node; }
			}
			return null;
		};
		const cover = find('window',null);
		test.assert(cover.background == 'black' && cover.left == 0 && cover.right == 0 && cover.top == 0 && cover.bottom == 0);
		test.assert(find('input',null).masked && find('text','Mission Year 2102') != null);
		find('button','Save and Exit').emit('click',{});
		find('button','CANCEL').emit('click',{});
		test.assert(!exited && !cover.removed && !boot.has_save('LOCAL'));
		find('button','Save and Exit').emit('click',{});
		for (node of display.nodes) { if (!node.removed && node.kind == 'input' && node.masked != true) { node.value = 'LOCAL'; } }
		find('button','SAVE').emit('click',{});
		test.assert(exited && boot.has_save('LOCAL')); display.ui.root.remove();
		#print('HOTSEAT_WRITE ' + #json_text_exact(scouts()));
	}
	const summary = boot.inspect_save('LOCAL',false,true);
	#print('HOTSEAT_SLOT ' + #json_text_exact([summary.filename,summary.year,summary.difficulty,summary.hotseat]));
	f.load_playable_world('LOCAL');
	#include('../default/game/events')(f.game);
	checkpoint('resumed-protected-handoff');
	test.assert(f.game.hotseat_status().enabled && state() == [2102,0,true,false]);
	let blocked = false;
	try { f.game.event('complete_turn',{}); } catch { : (err) => { blocked = true; } }
	const recovered = #include('./_ui_mocks').display();
	const screen = {modules:{menu:{menus:{left_menu:{el:recovered.ui.root.panel({})}}}}};
	screen.ui = recovered.ui; screen.game = f.game;
	#include('../default/ui/parts/game/hotseat')(screen);
	let field = null; let cover = null; let selected = false; let attempt = 'wrong';
	for (node of recovered.nodes) {
		if (node.kind == 'input') { field = node; }
		if (node.kind == 'window') { cover = node; }
	}
	field.read_secret = () => { return attempt; };
	field.select_all = () => { selected = true; };
	field.emit('input',{});
	test.assert(blocked && selected && !cover.removed && state() == [2102,0,true,false]);
	checkpoint('wrong-password-reselected');
	attempt = key; field.emit('input',{});
	test.assert(cover.removed && state() == [2102,0,false,false]);
	recovered.ui.root.remove();
	checkpoint('gaian-resumed');
	const actors = scouts(); test.assert(#sizeof(actors) == 2 && actors[0][2] == 'HOLD' && actors[1][2] == 'HOLD');
	#print('HOTSEAT_READ ' + #json_text_exact(actors));
	step(); test.assert(state() == [2102,1,true,false] && pass('','') && state() == [2102,1,false,false]);
	checkpoint('hive-resumed');
	f.retire();
});
