const behavior = #include('./_behavior');
behavior.scenario('Commlink, treaty and Council controls commit through native event results', () => {
	const f = #include('./_diplomacy_editor_replay')(); const game = f.game;
	f.menu_action(0); f.row(1); f.button('OK');
	f.menu_action(17); f.button('OK');
	for (let partner = 0; partner < 6; partner++) { f.row(partner); f.toggle(0); }
	f.button('OK'); f.menu_action(0);
	test.assert(#sizeof(game.get_contacts()) == 6);
	f.drawer(); f.button('Yang'); test.assert(game.diplomacy.view(0).stage == 'greeting');
	f.button('OK');
	// The production fixture's installed starting-technology inputs determine
	// which preliminary proposals can be made in this game.
	for (stage of ['barter', 'appeal']) {
		if (game.diplomacy.view(0).stage == stage) { f.row(0); f.button('OK'); }
	}
	test.assert(game.diplomacy.view(0).stage == 'treaty');
	f.button('OK'); test.assert(game.diplomacy.view(0).stage == 'treaty_ack');
	f.button('OK'); f.button('OK'); f.button('OK');
	test.assert(game.diplomacy.view(0).stage == 'closed' && (game.diplomacy.flags(0, 1) / 2) % 2 == 1);
	f.drawer(); f.button('Council'); f.button('OK');
	test.assert(game.council.view(0).phase == 'ballot');
	f.button('Vote'); f.row(1); f.button('OK');
	test.assert(game.council.view(0).phase == 'result' && game.council.view(0).governor == 6);
	f.button('OK');
	test.assert(game.council.view(0).phase == 'idle' && game.get_turn() == 1);
	f.retire();
});
behavior.scenario('Incoming contact keeps its pending offer across the faction profile and technology Datalinks', () => {
	const initial = []; const sites = [[19,67],[1,3],[12,8],[37,53],[32,20],[9,13],[14,60]];
	for (let i = 0; i < 7; i++) {
		const rows = []; for (let j = 0; j < 8; j++) { rows :+ [0,0,0,7,0,(0-1)]; }
		const tile = sites[i]; initial :+ [rows,10,[i],tile[0],tile[1]];
	}
	const f = #include('./_diplomacy_replay')(initial,false); const game = f.game;
	const ui = #include('./_diplomacy_editor_replay')(f); f.step();
	test.assert(ui.inspect('rows') == 'SWITCH TO MAIN VIEWSCREEN,CLOSE THE CHANNEL,DISPLAY FACTION LEADER PROFILE');
	const incoming = game.diplomacy.view(0).revision;
	ui.row(2); ui.button('OK'); test.assert(ui.inspect('title') == #uppercase(game.get_player(1).get_faction().identity[4] + ' ' + game.get_player(1).get_faction().identity[0]));
	ui.button('Back'); test.assert(game.diplomacy.view(0).revision == incoming && ui.inspect('title') == 'COMMUNICATIONS OFFICER');
	ui.row(0); ui.button('OK'); ui.button('OK'); const offer = game.diplomacy.view(0); test.assert(offer.stage == 'barter');
	ui.row(#sizeof(offer.choices)); ui.button('OK'); test.assert(ui.inspect('title') == 'DATALINKS');
	ui.button('Back'); test.assert(game.diplomacy.view(0).revision == offer.revision && game.diplomacy.view(0).stage == 'barter'); f.retire();
});
