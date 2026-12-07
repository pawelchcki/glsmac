const behavior = #include('./_behavior');
behavior.scenario('the score report retains its year, score and modal under contextual help', () => {
	const display = #include('./_ui_mocks').display();
	display.ui.get_height = () => { return 768; };
	const game = {}; const players = []; const bases = [];
	for (let i = 0; i < #sizeof(owned); i++) {
		const slot = i + 0;
		players :+ {id:slot,get_faction:() => { return {identity:['','','',slot == 0 ? 'Gaian' : 'Rival'],name:'Faction ' + #to_string(slot)}; }};
	}
	for (row of cities) {
		const player = players[row[0] - 1]; const size = row[1] + 0;
		bases :+ {get_owner:() => { return player; },get_size:() => { return size; }};
	}
	game.get_player = () => { return players[0]; }; game.get_players = () => { return players; };
	game.get_bm = () => { return {get_bases:() => { return bases; }}; };
	game.get_year = () => { return 2100 + turn; }; game.get = (name) => { return []; };
	game.technologies = {has_tech:(id,faction) => {
		for (tech of owned[faction - 1]) { if (tech == id) { return true; } } return false;
	}};
	const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}}};
	p.ui = display.ui; p.game = game;
	p.glsmac = {load_smac_text:(name,format) => { return {ids:() => { return []; }}; }};
	const manager = #include('../default/ui/parts/game/popup/popup');
	manager.available_popups = ['score','datalinks']; manager.no_sliding = true; manager.init(p);
	const score = p.modules.score;
	const result = [];
	const record = () => {
		const depth = manager.suspended == null ? 1 : 2;
		const state = {depth:depth,turn:score.year - 2100,score:#to_int(score.value.text)};
		if (manager.popup.id == 'datalinks') {
			const view = manager.popup_def.view;
			const address = #to_string(view.article); state.article = manager.popup_def.library.articles[address].id + 0; state.category = view.category + 0; state.history = #clone(view.history);
			state.controls = 0; for (node of manager.popup_def.body.children) { if (node.kind == 'button' && node.width == 233) { state.controls = state.controls + 1; } }
			test.assert(manager.suspended.data.el.is_visible(), 'retained score window');
			test.assert(!score.active && manager.popup.el.is_visible(), 'active Datalinks overlay');
		} else { test.assert(score.active && manager.popup.el.is_visible(), 'active score report'); }
		result :+ state;
	};
	const unmodified = #json_text_exact([owned,cities]);
	test.assert(score.open([['Economic Victory',adjustments[0]],['Rare Life Forms -25%',adjustments[1]]])); record();
	for (action of ['BACK','EXIT']) {
		score.links.emit('click',{}); record();
		let clicked = false;
		for (node of manager.popup_def.body.children) {
			if (node.kind == 'button' && node.text == action) { node.emit('click',{}); clicked = true; break; }
		}
		test.assert(clicked && manager.popup.id == 'score'); record();
	}
	score.close.emit('click',{}); test.assert(!manager.is_shown() && unmodified == #json_text_exact([owned,cities]));
	#print('DISCOVERY_STATE|' + #json_text_exact(result));
});

behavior.scenario('the live Laboratory report opens the score and its contextual help', () => {
	const f = #include('./_research_ui_fixture')(false,false,true);
	test.assert(f.key('F2') && f.popup.popup.id == 'laboratories');
	f.popup.popup_def.score.emit('click',{});
	test.assert(f.popup.popup.id == 'score' && f.popup.popup_def.year == f.game.get_year());
	const before = f.game.get_research_science(f.owner.id);
	f.popup.popup_def.links.emit('click',{});
	test.assert(f.popup.popup.id == 'datalinks' && f.popup.popup_def.view.history == [10004]);
	f.key('ESCAPE'); test.assert(f.popup.popup.id == 'score');
	f.popup.popup_def.close.emit('click',{}); test.assert(!f.popup.is_shown() && f.game.get_research_science(f.owner.id) == before);
	f.view.root.remove();
});
