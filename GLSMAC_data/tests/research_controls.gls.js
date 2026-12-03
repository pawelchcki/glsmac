const behavior = #include('./_behavior');
const fixture = #include('./_research_ui_fixture');

behavior.scenario('F2 report reads native science and source labels without research commands', () => {
	const f = fixture(false); f.open(); f.dialog.rows[1].el.emit('click', {}); f.deliver();
	f.set_turn(5); f.command('credit_research_income', {player_id: f.owner.id + 0, turn_id: 5, income: 7}, 0);
	const before = f.game.get_research_science(f.owner.id); const requests = #sizeof(f.pending.requests);
	test.assert(!f.key('F2', {shift: true}) && !f.popup.is_shown());
	test.assert(f.key('F2') && f.popup.popup.id == 'laboratories');
	const report = f.popup.popup_defs.laboratories;
	test.assert(report.header.text == 'SYNTHETIC LABORATORY REPORT' && report.summary.text == 'SYNTHETIC LABEL 689');
	test.assert(report.accumulated.text == 'Synthetic label 377: 7' && report.per_turn.text == 'Synthetic label 378: 1');
	test.assert(report.target.text != '' && f.game.get_research_science(f.owner.id) == before);
	test.assert(!f.controller.open_laboratories() && #sizeof(f.pending.requests) == requests);
	f.key('ESCAPE'); test.assert(!f.popup.is_shown());
	f.key('F2'); const stale = report.ok; report.ok.emit('click', {});
	test.assert(!f.popup.is_shown()); f.key('F2'); stale.emit('click', {});
	test.assert(f.popup.is_shown()); f.key('ENTER'); test.assert(!f.popup.is_shown());
	f.view.root.remove(); test.assert(!f.controller.open_laboratories());
});

behavior.scenario('HQ laboratory source identity shares F2 and respects inactive turns', () => {
	const f = fixture(true); f.menu.open('left_menu'); f.menu.menus.left_menu.items[1].el.emit('click', {});
	for (row of f.menu.menus.left_menu_hq.items) { if (row.entry.source_index == 5) { row.el.emit('click', {}); } }
	test.assert(f.popup.popup.id == 'laboratories' && !f.menu.menus.left_menu.is_open);
	test.assert(#sizeof(f.pending.requests) == 0 && f.game.get_research_science(f.owner.id).accumulated == 0);
	f.key('ENTER'); f.events.emit('turn_status', {status: 'please_wait'});
	test.assert(!f.key('F2') && !f.popup.is_shown());
	f.view.root.remove();
});

behavior.scenario('real Shift R opens source-driven directed choices ordered by native category and source ID', () => {
	const f = fixture(false); test.assert(f.key('R', {shift: true}));
	test.assert(f.popup.is_shown() && f.dialog.header.text == 'SYNTHETIC RESEARCH' && #sizeof(f.dialog.rows) == 4);
	const ids = []; const labels = [];
	for (row of f.dialog.rows) { ids :+ row.id; labels :+ row.category.text; }
	test.assert(ids == [2, 1, 7, 9] && labels == ['EXPLORE 1', 'DISCOVER 1', 'BUILD 1', 'CONQUER 1']);
	test.assert(f.key('ESCAPE') && f.popup.is_shown() && #sizeof(f.pending.requests) == 0);
	f.dialog.rows[1].el.emit('click', {});
	test.assert(#sizeof(f.pending.requests) == 1 && f.pending.requests[0].data == {target_id: 1});
	test.assert(f.game.get_research_state(f.owner.id).target_id == (0 - 1));
	f.deliver(); test.assert(!f.popup.is_shown() && f.game.get_research_state(f.owner.id).target_id == 1);
	test.assert(f.open() && f.popup.is_shown()); f.key('ESCAPE');
	test.assert(f.popup.is_shown() && f.game.get_research_state(f.owner.id).target_id == 1);
	f.view.root.remove();
});

for (closing of ['escape', 'enter', 'ok']) {
	const close = closing;
	behavior.scenario('empty native directed research closes through ' + close + ' without a target change', () => {
		const f = fixture(false); const definitions = f.game.get('technology_rules');
		for (entry of definitions) { entry.prerequisites = [(0 - 2), (0 - 2)]; }
		f.with_write(() => { f.game.technologies.replace(#include('../default/game/technology_rules').plan(definitions, f.game.get_players())); });
		f.game.set('technology_rules', definitions);
		const before = f.game.get_research_state(f.owner.id);
		test.assert(f.key('R', {shift: true}) && f.popup.is_shown() && #sizeof(f.dialog.rows) == 0);
		test.assert(f.view.find('text', 'text', 'No research targets are available.').text == 'No research targets are available.');
		if (close == 'ok') { f.dialog.ok.emit('click', {}); }
		else { test.assert(f.key(close == 'escape' ? 'ESCAPE' : 'ENTER')); }
		test.assert(!f.popup.is_shown() && #sizeof(f.pending.requests) == 0);
		test.assert(f.game.get_research_state(f.owner.id) == before);
		test.assert(f.open() && #sizeof(f.dialog.rows) == 0);
		f.key('ESCAPE'); test.assert(!f.popup.is_shown());
		f.view.root.remove();
	});
}

behavior.scenario('mounted HQ source identity reaches the same research controller', () => {
	const f = fixture(true); test.assert(f.hq());
	test.assert(f.popup.is_shown() && f.dialog.header.text == 'SYNTHETIC PRIORITIES' && !f.menu.menus.left_menu.is_open);
	test.assert(f.dialog.rows[0].el.text == 'AREA A' && f.dialog.rows[0].check.text == 'X' && f.dialog.ok.text == 'ACCEPT');
	f.view.root.remove();
});

for (closing of ['ok', 'escape', 'enter']) {
	const close = closing;
	behavior.scenario('blind checkbox changes reach native state and persist through ' + close, () => {
		const f = fixture(true); f.open(); f.dialog.rows[2].el.emit('click', {});
		test.assert(f.dialog.rows[2].check.text == '' && #sizeof(f.pending.requests) == 1);
		f.dialog.rows[2].check.emit('click', {}); test.assert(#sizeof(f.pending.requests) == 1);
		f.deliver(); test.assert(f.dialog.rows[2].check.text == 'X');
		if (close == 'ok') { f.dialog.ok.emit('click', {}); }
		else { f.key(close == 'escape' ? 'ESCAPE' : 'ENTER'); }
		test.assert(!f.popup.is_shown()); f.open();
		test.assert(f.dialog.rows[0].check.text == 'X' && f.dialog.rows[2].check.text == 'X');
		f.dialog.rows[0].check.emit('click', {}); f.deliver(); f.dialog.rows[2].check.emit('click', {}); f.deliver();
		f.dialog.ok.emit('click', {}); f.open();
		for (row of f.dialog.rows) { test.assert(row.check.text == ''); }
		f.view.root.remove();
	});
}

behavior.scenario('unrelated receipts cannot confirm pending research and rejection allows retry', () => {
	const f = fixture(false); f.open(); f.dialog.rows[0].el.emit('click', {});
	f.events.emit('event_result', {name: 'set_research_target', caller: f.owner.id + 1, data: {target_id: 2}, success: true});
	f.events.emit('event_result', {name: 'set_research_target', caller: f.owner.id, data: {target_id: 1}, success: true});
	f.dialog.rows[1].el.emit('click', {});
	test.assert(f.popup.is_shown() && #sizeof(f.pending.requests) == 1 && f.dialog.pending != null);
	f.deliver(false); test.assert(f.popup.is_shown() && f.dialog.pending == null && f.game.get_research_state(f.owner.id).target_id == (0 - 1));
	f.dialog.rows[1].el.emit('click', {}); f.deliver();
	test.assert(!f.popup.is_shown() && f.game.get_research_state(f.owner.id).target_id == 1);
	f.view.root.remove();
});

behavior.scenario('pending request survives closure and reopening without acknowledging a later presentation', () => {
	const f = fixture(false); f.open(); const old = f.dialog.rows[0].el;
	old.emit('click', {}); f.popup.hide('research'); f.open();
	f.dialog.rows[0].el.emit('click', {}); test.assert(#sizeof(f.pending.requests) == 1);
	f.deliver(); test.assert(f.popup.is_shown() && f.dialog.pending == null && f.game.get_research_state(f.owner.id).target_id == 2);
	f.dialog.rows[1].el.emit('click', {}); f.deliver();
	test.assert(!f.popup.is_shown() && f.game.get_research_state(f.owner.id).target_id == 1);
	f.view.root.remove();
});

behavior.scenario('modal ownership inactive turns and removed controllers prevent research submission', () => {
	const f = fixture(true); f.popup.show('please_dont_go', (result) => {});
	test.assert(!f.open() && #sizeof(f.pending.requests) == 0);
	f.popup.hide('please_dont_go'); f.events.emit('turn_status', {status: 'please_wait'});
	test.assert(!f.open()); f.events.emit('turn_status', {status: 'active'}); f.open();
	const saved_open = f.controller.open; const saved_submit = f.dialog.submit; const generation = f.dialog.generation;
	f.view.root.remove(); test.assert(!saved_open()); saved_submit(0, generation);
	test.assert(#sizeof(f.pending.requests) == 0);
});

for (branch of [true,false]) {
	const enabled = branch == true;
	behavior.scenario('directed breakthrough voice ' + (enabled ? 'enabled' : 'disabled'), () => {
		const f = fixture(false,true); const voice = f.popup.popup_defs.research_voice;
		if (!enabled) {
			voice.open(); voice.button.emit('click',{});
			voice.ok.emit('click',{});
			test.assert(!voice.enabled && f.voices == ['']);
		}
		const size = #sizeof(f.voices);
		f.command('set_research_target',{target_id:1});
		f.command('advance_research',{player_id:f.owner.id + 0,turn_id:f.game.get_turn(),target_id:1,income:8,requirement:8},0);
		f.events.emit('research_breakthrough',{technology_id:1});
		test.assert(f.popup.popup.id == 'research_breakthrough');
		test.assert(#sizeof(f.voices) == size + (enabled ? 1 : 0));
		if (enabled) { test.assert(f.voices[size] != ''); }
		f.key('ENTER'); f.deliver(); test.assert(f.popup.popup.id == 'research');
		test.assert(#sizeof(f.voices) == size + (enabled ? 1 : 0));
		f.dialog.rows[0].el.emit('click',{}); f.deliver(); f.deliver();
		test.assert(f.popup.popup.id == 'research_monument','accepted next goal');
		const last = #sizeof(f.voices) - 1;
		test.assert(f.voices[last] == '');
	});
}
