return (p) => {
	const game = p.game; const menu = p.modules.menu; const popup = p.modules.popup;
	const owner = menu.menus.left_menu.el;
	let shown_turn = 0; let pending = null; let ending = null;
	const show = (id,title,message,rows,accept,cancel) => {
		const model = {id:id,title:title,message:message,rows:rows,buttons:[{label:'OK',run:accept}],escape:cancel};
		popup.set('commlink',model); popup.show('commlink');
	};
	const close = (index) => { popup.clear(); };
	const propose = () => {
		if (pending != null) { return false; }
		const actor = game.get_player().id; const quote = game.victory.quote(actor);
		if (!quote.available) { return false; }
		menu.close_all();
		const command = {turn:game.get_turn(),cost:quote.cost};
		const approve = (index) => {
			if (index != 1) { close(index); return; }
			if (pending != null) { return; }
			pending = command; game.event('energy_market',command);
		};
		show('energy_market','Chief Economist','Our plan to corner the global energy market and bring the other factions to their knees can be put into effect for ' +
			#to_string(quote.cost) + ' energy credits. Shall I put the plan into effect?',
			['No. Let us wait until the time is ripe.','Initiate our master plan!'],approve,close);
		return true;
	};
	const objectives = (from_menu) => {
		const state = game.victory.view();
		const rules = #include('../../../game/scenario').settings(game);
		if (rules.stock == 'dogpile') {
			if (#typeof(p.modules.dismiss_dogpile_guide) == 'Callable') { p.modules.dismiss_dogpile_guide(); }
			menu.close_all();
			const controlled = #include('../../../game/world/dogpile').controlled(game,rules);
			show('scenario_objectives','Dogpile on the Hive','Objectives: Control as many objective bases as possible by M.Y. ' +
				#to_string(rules.parameters[5]),['Objective bases currently under your control: ' + #to_string(controlled)],close,close);
			return true;
		}
		if (state.owner < 0) { return false; }
		menu.close_all();
		const stock = #typeof(rules.stock) == 'String' ? rules.stock : game.get_stock_scenario();
		const title = stock == 'conquer' ? 'Gaian Conquest!' : (stock == 'explore' ? 'Explore & Expand' : 'Review Scenario Objectives');
		const rows = ['Objectives achieved: ' + #to_string(state.objectives)];
		if (stock == 'explore') {
			rows :+ ('Objectives for victory: ' + #to_string(state.required_objectives));
			rows :+ ('Objectives for sudden-death victory: ' + #to_string(rules.parameters[1]));
		}
		const message = stock == 'explore' ? 'Explore the local Mind Worms and found a base with a Colony Pod.' : (stock == 'conquer' ? 'Eradicate the Gaian faction.' : '');
		const dismiss = (index) => {
			popup.clear();
			if (from_menu) { menu.open('left_menu',{align:'bottom left',left:0,bottom:menu.bottom_bar_height}); }
		};
		show('scenario_objectives',title,message,rows,dismiss,dismiss);
		return true;
	};
	owner.listen(game,'event_result',(event) => {
		if (event.name == 'combat_response' && event.success && game.victory.view().kind == 'defeat') { ending(); return; }
		if (event.name != 'energy_market' || event.caller != game.get_player().id || pending == null || event.data != pending) { return; }
		pending = null;
		if (!event.success) { popup.clear(); return; }
		const year = game.get_year() + game.victory.market(event.caller).deadline - game.get_turn();
		show('energy_market_approved','Chief Economist','Excellent! I estimate that Planet will be ours in M.Y. ' + #to_string(year) + '!',[],close,close);
	});
	ending = () => {
		const state = game.victory.view();
		if (state.turn == 0 || state.turn == shown_turn || state.continued || state.kind == 'diplomatic' || state.kind == 'transcendence') { return; }
		shown_turn = state.turn;
		const next = (index) => { popup.clear(); p.modules.endgame.open(state.kind,state); };
		let title = 'Victory'; let message = '';
		if (state.kind == 'defeat') { title = 'Defeat'; message = 'Your faction has been eradicated.'; }
		else if (state.kind == 'scenario_defeat') { title = 'End of Scenario'; message = 'M.Y. ' + #to_string(state.final_year); }
		else {
			const name = game.get_player(state.winner).get_faction().identity[0];
			if (state.kind == 'economic') { title = 'Economic Victory!'; message = name + ' has cornered the global energy market.'; }
			if (state.kind == 'cooperative') { title = 'Cooperative Victory!'; message = 'The surviving factions are united in pact.'; }
			if (state.kind == 'conquest') { message = name + ' has conquered Planet.'; }
			if (state.kind == 'scenario_victory') {
				message = name + ' has achieved the scenario objectives.';
				if (state.enemy >= 0 && !game.get_player(state.enemy).is_alive()) {
					message = name + ' has eradicated the ' + game.get_player(state.enemy).get_faction().identity[2] + ' faction.';
				}
			}
		}
		show('game_victory',title,message,[],next,next);
	};
	owner.listen(game,'scenario_capture',(e) => {
		if (e.victor != game.get_player().id) { return; }
		const city = e.base;
		const inspect = (index) => {
			popup.clear();
			game.select_base(city); popup.set('base_screen',{base:city}); popup.show('base_screen');
		};
		const next = (index) => {
			if (!e.eradicated) {
				const stock = #include('../../../game/world/stock_scenario');
				if (stock.capture_review_city(game,e.victor) != null) { game.event('review_scenario_capture',{turn:game.get_turn()}); }
				inspect(index); return;
			}
			const faction = game.get_player(e.defeated).get_faction();
			const text = 'The ' + faction.identity[2] + ' faction has been eradicated. ' + #trim(faction.identity[4] + ' ' + faction.identity[0]) + ' has been captured.';
			show('scenario_eradication','Security Chief',text,[],inspect,inspect);
		};
		show('scenario_capture','Security Chief',city.name + ' captured. ' + #to_string(e.credits) + ' energy credits diverted.',[],next,next);
	});
	owner.listen(game,'turn',ending);
	for (header of menu.headers) {
		if (#is_defined(header.market)) {
			const parts = #split(#uppercase(#trim(header.market.shortcut)), '-');
			let hint = ''; for (part of parts) { hint += (hint == '' ? '' : '+') + part; }
			menu.market_shortcut = hint; header.market.open = propose;
		}
		if (#is_defined(header.objectives)) { header.objectives.open = () => { return objectives(true); }; }
	}
	// The ordinary opening omits both special HQ commands. Rebuild the
	// retained child only when affordability or scenario eligibility changes.
	menu.prepare_victory = (id) => {
		for (header of menu.headers) {
			if (header.id == id && (#is_defined(header.market) || #is_defined(header.objectives))) {
				let changed = false;
				for (field of ['market','objectives']) {
					const command = header[field];
					if (#is_defined(command)) {
						const needed = field == 'market' ? game.victory.quote(game.get_player().id).available : (game.victory.view().owner >= 0 || #include('../../../game/scenario').settings(game).stock == 'dogpile');
						let found = false; const kept = [];
						for (entry of header.entries) {
							if (entry.source_index == command.source_index) { found = true; if (needed) { kept :+ command; } }
							else { kept :+ entry; }
						}
						if (needed != found) {
							if (needed) { kept :+ command; }
							header.entries = kept; changed = true;
						}
					}
				}
				if (changed && #is_defined(menu.menus[id])) {
					const prior = menu.menus[id]; prior.el.remove();
					const child = menu.create_menu(header.entries,menu.child_width);
					menu.menus[id] = child; menu.bind_child(id,child);
				}
			}
		}
	};
	#include('shortcuts')(p,owner,(e) => {
		if (popup.is_shown()) { return false; }
		if ((e.key == '=' || e.code == '=' || e.code == 'EQUALS') && e.modifiers == {}) { return objectives(false); }
		if (#is_defined(menu.market_shortcut)) {
			let hint = '';
			if (e.modifiers.ctrl == true) { hint += 'CTRL+'; }
			if (e.modifiers.shift == true) { hint += 'SHIFT+'; }
			if (e.modifiers.alt == true) { hint += 'ALT+'; }
			if (hint + e.code == menu.market_shortcut) { return propose(); }
		}
		return false;
	});
	ending();
};
