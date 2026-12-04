const service = #include('../../../../game/workshop');
const modal = #include('modal');
const draw = #include('view');
let next_request = 0;

// A session holds the uncommitted recipe. Design table mutations go through
// the game event, then the open editor rereads the authoritative result.
return (p, current, on_close, initial_choice, defer_reopen, prototype_facility) => {
	const game = p.game; const player = game.get_player();
	const s = {owner: player.id, turn: game.get_turn(), modal: null, pending: null, offset: 0, closed: false, cached_usage: null};
	s.ui = p.ui; s.width = p.ui.get_width(); s.height = p.ui.get_height();
	s.compact_classic = s.width == 800 && s.height == 600 && #is_defined(p.glsmac) && #is_defined(p.glsmac.config) && p.glsmac.config['ui-edition'] == 'classic';
	s.layout = #js_call('ui/workshop', 'layout', {width: s.width, height: s.height});
	s.refresh = () => {
		s.state = service.state(game, player); s.tech = service.technologies(game, player);
		s.factor = service.row_minerals(game, player);
	};
	s.refresh();
	s.live = () => { return !s.closed && current() && game.get_turn() == s.turn && game.get_player().id == s.owner; };
	const context = () => { return {state: s.state, technologies: s.tech}; };
	const policy = (method, args) => { return service.policy(game, method, args); };
	s.roster = () => { return policy('roster', context()); };
	s.preview = () => { return policy('preview', {state: s.state, draft: s.draft}); };
	s.prototype_price = (preview) => {
		const charged = #typeof(player.get_difficulty_level) == 'Callable' && player.get_difficulty_level() != 'Citizen';
		return policy('mineralPrice', {rows: preview.rows, rowMinerals: s.factor,
			prototype: charged && !preview.prototyped && prototype_facility != true});
	};
	s.options = (field) => { return policy('options', {draft: s.draft, technologies: s.tech, field: field}); };
	s.existing = () => {
		for (d of s.roster()) {
			if (d.slot == s.draft.slot && d.chassis == s.draft.chassis && d.weapon == s.draft.weapon &&
				d.armor == s.draft.armor && d.reactor == s.draft.reactor && d.ability1 == s.draft.ability1 && d.ability2 == s.draft.ability2) { return d; }
		}
		return null;
	};
	s.unit_definition = () => {
		const rules = game.get('starting_unit_rules');
		for (rule of rules) {
			if (#is_defined(rule.source_components)) {
				const c = rule.source_components;
				if (c.chassis == s.draft.chassis && c.weapon == s.draft.weapon && c.armor == s.draft.armor &&
					c.reactor + 1 == s.draft.reactor && s.draft.ability1 < 0 && s.draft.ability2 < 0) { return rule; }
			}
		}
		return {id: ''};
	};
	s.usage = (slot) => {
		if (#typeof(game.workshop_quote) != 'Callable') { return null; }
		const quote = game.workshop_quote(s.owner, s.turn, service.choice(slot), '', 0);
		if (s.cached_usage != null && s.cached_usage.slot == slot) { quote.in_production = s.cached_usage.count; }
		return quote;
	};
	s.frame = p.ui.root.window({align: 'top left', left: 0, top: 0, width: s.width, height: s.height,
		header_height: 0, zindex: 0.96, blocker: 'rgba(0,0,0,128)'});
	if (#is_defined(s.frame.presentation_role)) { s.frame.presentation_role('dialog', 'game.design_workshop'); }
	s.surface = s.frame.panel({align: 'top left', left: 0, top: 0, width: s.width, height: s.height});
	s.dialogs = modal(s);
	s.close = () => {
		if (s.closed) { return; }
		s.closed = true; s.dialogs.close(); s.frame.remove(); on_close();
	};
	s.draw = () => { draw(s); };
	s.draft = policy('open', context());
	if (#typeof(initial_choice) == 'String') {
		for (d of s.roster()) { if (service.choice(d.slot) == initial_choice) { s.draft = policy('select', {state: s.state, slot: d.slot}); } }
	}
	s.center = s.draft.slot + 0; s.source_slot = s.draft.slot + 0;
	s.select = (slot, recenter) => {
		const cards = s.roster();
		let found = false;
		for (d of cards) { if (d.slot == slot) { s.draft = policy('select', {state: s.state, slot: slot}); found = true; } }
		if (!found) { s.draft = policy('open', context()); s.draft.slot = slot; }
		s.source_slot = slot + 0;
		if (recenter == true) { s.center = slot + 0; s.offset = 0; }
		s.draw();
	};
	const change = (field, value) => {
		s.draft = policy('change', context() + {draft: s.draft, field: field, value: value}); s.draw();
	};
	s.pick = (field) => {
		s.dialogs.options(field, s.options(field), s.draft[field], (value) => { change(field, value); });
	};
	s.preset = (name) => {
		if (name == 'Garrison' || name == 'Scout' || name == 'Infantry') {
			change('chassis', 0); change('weapon', 0); return;
		}
		s.dialogs.notice('CHIEF ENGINEER', ['We cannot design that kind of unit with our current technology.']);
	};
	const send = (name, data, cb) => {
		if (!s.live() || s.pending != null) { return; }
		next_request++; data.workshop_request = next_request + 0;
		s.pending = {name: name, token: next_request + 0}; s.pending.cb = cb;
		game.event(name, data);
	};
	s.frame.listen(game, 'event_result', (e) => {
		const wait = s.pending;
		if (wait == null || !s.live() || e.name != wait.name || e.caller != s.owner || e.data.workshop_request != wait.token) { return; }
		s.pending = null; s.refresh();
		if (e.success) { wait.cb(); }
		else {
			s.draft = policy('open', context()); s.draw();
			s.dialogs.notice('CHIEF ENGINEER', ['The design or its production state has changed.']);
		}
	});
	s.frame.listen(game, 'turn', () => { if (!s.live()) { s.close(); } });
	s.finish = () => { s.close(); };
	const apply = (done) => {
		const next = policy('apply', context() + {draft: s.draft});
		const finish = () => {
			s.draft = next.draft; s.center = s.draft.slot + 0; s.source_slot = s.draft.slot + 0; s.offset = 0;
			if (done) { s.finish(); } else { s.draw(); }
		};
		if (next.warning != '') { s.dialogs.notice('OPERATIONS DIRECTOR', [next.warning], finish); return; }
		if (next.state == s.state) { finish(); return; }
		send('workshop_design', {action: 'apply', draft: s.draft, expected: s.state}, finish);
	};
	s.upgrade = (unit_id, return_to_map) => {
		const from = s.existing(); if (from == null) { return; }
		const source = service.choice(from.slot); let target = null; let quote = null;
		for (d of s.roster()) {
			if (target == null && d.slot != from.slot && !d.obsolete && (d.prototyped || d.slot < 64)) {
				const q = game.workshop_quote(s.owner, s.turn, source, service.choice(d.slot), unit_id);
				if (q.error == '') { target = d; quote = q; }
			}
		}
		const finish = () => { if (return_to_map) { s.close(); } };
		if (target == null) { s.dialogs.notice('OPERATIONS DIRECTOR', ['No eligible upgrade is available.'], finish); return; }
		const stats = (d) => {
			const info = policy('preview', {state: s.state, draft: d});
			return d.name + ' (' + #to_string(info.offense) + '-' + #to_string(info.defense) + '-' + #to_string(info.movement) + ')';
		};
		const money = #to_string(quote.cost) + ' energy credits';
		const reserves = #to_string(quote.credits) + ' credits in reserve.';
		if (quote.credits < quote.cost) {
			s.dialogs.notice('OPERATIONS DIRECTOR', [return_to_map ? 'This ' + stats(from) + ' unit could be upgraded' : 'To upgrade all of our obsolete ' + from.name + ' units',
				'to the new ' + stats(target) + ' model would cost ' + money + '.',
				'At present we have only ' + reserves], finish, true);
			return;
		}
		const first = return_to_map ? ('This ' + stats(from) + ' unit can be upgraded') :
			(quote.active == 1 ? 'Shall we upgrade our single obsolete ' : 'Shall we upgrade all our obsolete ') + stats(from);
		const lines = [first, 'to the new ' + stats(target) + ' model at a cost of ' + money + '?',
			'(' + #to_string(quote.credits) + ' available).'];
		s.dialogs.confirm('OPERATIONS DIRECTOR', lines, return_to_map ? 'Very well, make the upgrade.' : 'Yes, we need to modernize our weaponry.', () => {
			const target_slot = target.slot + 0;
			const prior_usage = s.usage(target_slot);
			send('workshop_operation', {source: source, target: service.choice(target_slot), unit_id: unit_id,
				turn_id: s.turn, cost: quote.cost, credits: quote.credits}, () => {
				if (return_to_map) { s.close(); } else { s.cached_usage = {slot: target_slot, count: prior_usage.in_production + 0}; s.select(target_slot, true); }
			});
		}, finish, return_to_map ? 'Never mind. Too expensive.' : 'No, we cannot afford that.', true);
	};
	s.act = (action) => {
		if (action == 'cancel') { s.finish(); return; }
		if (action == 'done' || action == 'apply') { apply(action == 'done'); return; }
		if (action == 'rename') {
			s.dialogs.rename(s.preview().name, (name) => { s.draft = policy('rename', {draft: s.draft, name: name}); s.draw(); });
			return;
		}
		const d = s.existing(); if (d == null) { return; }
		if (action == 'obsolete') {
			send('workshop_design', {action: action, slot: d.slot, expected: s.state}, () => {
				if (d.obsolete) { s.select(0, true); }
				else { s.draft = policy('open', context()); s.source_slot = s.draft.slot + 0; s.offset = 0; s.draw(); }
			});
		}
		if (action == 'retire' && d.slot >= 64) {
			const usage = s.usage(d.slot);
			const warning = usage == null ? 'All units of this type will be disbanded.' : (#to_string(usage.active) + ' active units will be disbanded.');
			s.dialogs.confirm('CHIEF ENGINEER', ['Retire ' + d.name + '?', warning],
				'Retire ' + d.name + ' design.', () => {
					send('workshop_design', {action: action, slot: d.slot, expected: s.state}, () => {
						s.draft = policy('open', context()); s.draft.weapon = 0; s.source_slot = s.draft.slot + 0; s.offset = 0; s.draw();
					});
				});
		}
		if (action == 'upgrade') { s.upgrade(0, false); }
	};
	s.frame.on('keydown', (e) => {
		if (!s.live()) { s.close(); return true; }
		if (s.modal == null && s.pending == null && e.modifiers == {}) {
			if (e.code == 'ESCAPE') { s.act('cancel'); }
			if (e.code == 'ENTER') { s.act('done'); }
		}
		return true;
	});
	s.frame.on('remove', () => { s.closed = true; s.dialogs.close(); });
	s.reopen = () => {
		if (service.reopen(game, player, s.state) != s.state) {
			send('workshop_design', {action: 'reopen', expected: s.state}, s.draw);
		}
	};
	s.draw();
	if (defer_reopen != true) { s.reopen(); }
	return s;
};
