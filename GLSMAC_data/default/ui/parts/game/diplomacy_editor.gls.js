const fields = {
	status: ['Commlink', 'Vendetta', 'Truce', 'Treaty', 'Pact', 'I have infiltrator', 'I want to talk', 'I want revenge',
		'I have surrendered', 'I shall betray', 'I am atrocity victim', 'Fight to the death', 'Fix current status as permanent'],
	personality: ['Explore: exploration, expansion, ecology, psi', 'Discover: high technology, prototypes, secret projects',
		'Build: formers and facilities', 'Conquer: strong military', 'Especially aggressive', 'Exceptionally peaceful',
		'Team up against human player', 'Cooperate with human player', 'Commit atrocities wantonly', 'Obliterate captured bases', 'Shamelessly betray human players'],
	strategy: ['Emphasize land power', 'Emphasize sea power', 'Emphasize air power', 'Attack objectives', 'Defend objectives',
		'Search objectives', 'Attack enemy HQ', 'Lots of colony pods', 'Lots of terraformers', 'Lots of sea bases', 'Lots of probe teams', 'Lots of missiles', 'Lots of artillery'],
};
const titles = {status: 'Diplomacy', personality: 'Personality', strategy: 'Strategy'};
return (p, show, close) => {
	const menu = p.modules.menu; const game = p.game;
	const state = {enabled: false, pending: null};
	const cancel = (index) => { if (state.pending == null) { close(false); } };
	const options = (kind, actor) => {
		const ids = []; const names = []; const drafts = [];
		const revision = game.diplomacy.view(game.get_player().id).revision;
		for (player of game.get_players()) {
			if ((kind == 'status' && player.id != actor) || (kind != 'status' && player.id == actor)) {
				const value = game.diplomacy.editor(actor, player.id);
				ids :+ (player.id + 0); names :+ (player.get_faction().identity[2] + '');
				drafts :+ {before: value[kind], after: value[kind]};
			}
		}
		if (#sizeof(ids) == 0) { cancel(0); return; }
		const current = {partner: 0};
		const display = () => {
			const index = current.partner; const draft = drafts[index]; const checks = [];
			const masks = []; let bit = 1;
			for (label of fields[kind]) {
				checks :+ {label: kind == 'strategy' && bit >= 8 ? 'Strategy: ' + label : label, checked: (draft.after / bit) % 2 == 1}; masks :+ bit; bit *= 2;
			}
			const change = (i) => {
				if (state.pending != null) { return; }
				const mask = masks[i]; draft.after = draft.after + ((draft.after / mask) % 2 == 1 ? (0 - mask) : mask); display();
			};
			const save = (unused) => {
				if (state.pending != null) { return; }
				const changes = []; let i = 0;
				for (row of drafts) {
					if (row.after != row.before) { changes :+ {to: ids[i], before: row.before, after: row.after}; }
					i++;
				}
				if (#sizeof(changes) == 0) { cancel(0); return; }
				const data = {kind: kind, from: actor, revision: revision, changes: changes};
				state.pending = data; game.event('diplomacy_edit', data);
			};
			const buttons = [{label: 'OK', run: save}, {label: 'Cancel', run: cancel}];
			if (kind == 'status') { buttons :+ {label: 'Clear', run: (unused) => { if (state.pending == null) { draft.after = 0; display(); } }}; }
			const identity = game.get_player(actor).get_faction().identity;
			const title = kind == 'status' ? 'Diplomacy for ' + identity[2] : 'Edit ' + titles[kind] + ' for ' + identity[4] + ' ' + identity[0] + ' of the ' + identity[2];
			const model = {id: 'editor_' + kind, title: title,
				message: '', rows: kind == 'status' ? names : [], selected: index, checks: checks, buttons: buttons, escape: cancel, toggle: change};
			if (kind == 'status') { model.choose = (i) => { if (state.pending == null) { current.partner = i; display(); } }; }
			show(model);
		};
		display();
	};
	const edit = (kind) => {
		if (!state.enabled) { return; }
		const names = []; const actors = [];
		for (player of game.get_players()) { actors :+ (player.id + 0); names :+ (player.get_faction().identity[2] + ''); }
		show({id: 'editor_chooser', title: 'Select a Faction', message: 'Select a faction.', rows: names,
			buttons: [{label: 'OK', run: (i) => { options(kind, actors[i]); }}, {label: 'Cancel', run: cancel}], escape: cancel});
	};
	const set_enabled = (enabled) => {
		state.enabled = enabled;
		if (#is_defined(menu.set_scenario_editor_enabled)) { menu.set_scenario_editor_enabled(enabled); }
		for (header of menu.headers) {
			if (header.source == 'SCENARIO') {
				for (entry of header.entries) {
					if (#is_defined(entry.source_index) && ((entry.source_index >= 17 && entry.source_index <= 19) || entry.source_index == 22)) { entry.dark = !enabled; }
				}
			}
		}
		const child = menu.menus.left_menu_scenario;
		if (#is_defined(child)) {
			for (row of child.items) {
				if (#is_defined(row.entry.source_index) && ((row.entry.source_index >= 17 && row.entry.source_index <= 19) || row.entry.source_index == 22)) { row.el.color = enabled ? 'rgb(176,212,235)' : 'black'; }
			}
		}
	};
	const parameters = () => {
		if (!state.enabled) { return; }
		const actor = game.get_player().id; const current = game.diplomacy.editor(actor, actor);
		const field = {value: #to_string(current.sunspots)};
		const save = (unused) => {
			if (state.pending != null) { return; }
			let duration = (0 - 1);
			try { duration = #to_int(field.value); } catch { : (err) => {} }
			if (duration < 0 || duration > 32767 || #to_string(duration) != field.value) {
				p.process_message('Enter a whole number from 0 to 32767.'); return;
			}
			if (duration == current.sunspots) { cancel(0); return; }
			const data = {kind: 'sunspots', from: actor, revision: current.revision, changes: [{to: actor, before: current.sunspots, after: duration}]};
			state.pending = data; game.event('diplomacy_edit', data);
		};
		const model = {id: 'scenario_parameters', title: 'Scenario Parameters', message: 'Years of sunspot disruption remaining', rows: [],
			buttons: [{label: 'OK', run: save}, {label: 'Cancel', run: cancel}], escape: cancel};
		model.field = field; show(model);
	};
	const toggle = () => {
		if (state.enabled) { set_enabled(false); menu.close_all(); return; }
		show({id: 'editor_warning', title: 'Scenario Editor', message: 'Activate the Scenario Editor for this game?', rows: ['No', 'Yes'],
			buttons: [{label: 'OK', run: (i) => { set_enabled(i == 1); cancel(0); }}], escape: cancel});
	};
	for (header of menu.headers) {
		if (header.source == 'SCENARIO') {
			for (entry of header.entries) {
				if (#is_defined(entry.source_index)) {
					const id = entry.source_index;
					if (id == 0) { entry.open = toggle; }
					if (id == 17) { entry.open = () => { edit('status'); }; }
					if (id == 18) { entry.open = () => { edit('personality'); }; }
					if (id == 19) { entry.open = () => { edit('strategy'); }; }
					if (id == 22) { entry.open = #typeof(menu.edit_scenario_parameters) == 'Callable' ?
						() => { if (state.enabled) { menu.edit_scenario_parameters(); } } : parameters; }
				}
			}
		}
	}
	const owner = menu.menus.right_menu.el;
	owner.listen(game, 'event_result', (e) => {
		if (state.pending == null || e.name != 'diplomacy_edit' || e.caller != game.get_player().id || e.data.kind != state.pending.kind || e.data.from != state.pending.from || e.data.revision != state.pending.revision) { return; }
		const data = state.pending; state.pending = null;
		if (e.success) { close(false); }
		else { if (data.kind == 'sunspots') { parameters(); } else { options(data.kind, data.from); } p.process_message('Faction settings changed. Review the current values before saving.'); }
	});
	state.enable = set_enabled; return state;
};
