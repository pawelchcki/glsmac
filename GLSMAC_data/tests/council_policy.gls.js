const behavior = #include('./_behavior');
const fixture = #include('./_council_fixture');
const contacts = [1,2,3,4,5,6];
const direct = (f, action, value) => {
	const v = f.view();
	return f.with_write(() => { return f.game.council.apply(0, f.game.get_turn(), v.revision, action, value); });
};
behavior.scenario('TypeScript Council policy handles faction bonuses, voting and policy changes', () => {
	test.assert(#js_call('tests/council', 'run', {}) == 19);
});
behavior.scenario('Council salvage is awarded once at acknowledgement and rolled back on all seven seats', () => {
	const f = fixture([77], 1, contacts); const start = f.credits();
	const open = direct(f, 'open', 2); test.assert(f.game.diplomacy.flags(1,2) == 8);
	f.with_write(() => { f.game.council.rollback(open); });
	test.assert(f.game.diplomacy.flags(1,2) == 0 && f.game.diplomacy.flags(0,1) == 8);
	f.act('open', 2); f.act('vote', (0 - 1)); test.assert(f.credits() == start);
	const receipt = direct(f, 'ack', 0);
	test.assert(f.credits() == [511,510,510,610,510,510,510]);
	test.assert(#is_defined(f.reason('ack', 0)));
	f.with_write(() => { f.game.council.rollback(receipt); });
	test.assert(f.credits() == start && f.view().phase == 'result');
	f.act('ack', 0); test.assert(f.credits() == [511,510,510,610,510,510,510]); f.retire();
});
behavior.scenario('Both Council climate motions change native elevation only on acknowledgement and support rollback', () => {
	for (proposal of [4,5]) {
		const f = fixture([62], 2, contacts);
		const terrain = () => { return f.game.tm.get_terrain_state(8,8).elevation.center; };
		const previous = terrain();
		f.act('open', proposal); const result = f.act('vote', (0 - 1)); test.assert(result.outcome == 1 && terrain() == previous);
		const receipt = direct(f, 'ack', 0); const changed = terrain();
		test.assert(proposal == 4 ? changed > previous : changed < previous);
		f.with_write(() => { f.game.council.rollback(receipt); }); test.assert(terrain() == previous && f.view().climate == 0);
		f.retire();
	}
});
behavior.scenario('Charter repeal restores commerce between a treaty partner and a recorded atrocity victim', () => {
	const f = fixture([17], 1, contacts); const game = f.game;
	const edit = (mask) => {
		const r = game.diplomacy.editor(0,1);
		game.event('diplomacy_edit', {from:0,kind:'status',changes:[{to:1,before:r.status,after:mask}],revision:r.revision});
		f.process_events(); test.assert(game.diplomacy.editor(0,1).status == mask);
	};
	edit(9);
	test.assert(game.diplomacy.commerce(f.capital.id) == 1);
	edit(1033);
	test.assert(game.diplomacy.commerce(f.capital.id) == 0);
	f.act('open', 8); f.act('vote', (0 - 1)); f.act('ack', 0);
	test.assert(game.diplomacy.commerce(f.capital.id) == 1);
	const before = game.diplomacy.flags(1,0);
	const receipt = f.with_write(() => { return game.diplomacy.engage(0,1); });
	test.assert(game.diplomacy.flags(0,1) % 32 == 24 && game.diplomacy.flags(1,0) % 32 == 24);
	test.assert(game.diplomacy.policy_input(0,1).friction == 9 && game.diplomacy.commerce(f.capital.id) == 0);
	f.with_write(() => { game.diplomacy.rollback(receipt); });
	test.assert(game.diplomacy.flags(1,0) == before && game.diplomacy.commerce(f.capital.id) == 1); f.retire();
});
behavior.scenario('Sunspots suspend new calls through the event queue until the last disrupted year ends', () => {
	const f = fixture([17], 1, contacts); const game = f.game;
	const row = game.diplomacy.editor(0,0);
	game.event('diplomacy_edit', {kind:'sunspots',from:0,revision:row.revision,changes:[{to:0,before:0,after:2}]});
	f.process_events();
	for (let year = 1; year <= 2; year++) {
		f.set_declared_turn(year);
		test.assert(game.diplomacy.view(0).sunspots == true);
		game.event('council_action',{turn:year,revision:f.view().revision,action:'open',value:8});
		f.process_events(); test.assert(f.view().phase == 'idle');
		game.event('diplomacy_action',{peer:1,action:'open',revision:game.diplomacy.view(0).revision});
		f.process_events(); test.assert(game.diplomacy.view(0).stage == 'closed');
	}
	f.set_declared_turn(3);
	test.assert(game.diplomacy.view(0).sunspots == false);
	f.act('open',8); test.assert(f.view().phase == 'ballot'); f.retire();
});
