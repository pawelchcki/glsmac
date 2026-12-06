const text = #include('diplomacy_text');
return (p) => {
	const game = p.game; const menu = p.modules.menu; const popup = p.modules.popup;
	const owner = menu.menus.right_menu.el;
	const state = {pending: null, council: false, alive: true, council_revision: (0 - 1), resume_turn: false, victory: false, welcome: false};
	const show = (model) => {
		if (!state.alive) { return; }
		popup.set('commlink', model); popup.show('commlink');
	};
	const close = (drawer) => {
		if (popup.is_shown() && popup.popup.id == 'commlink') { popup.clear(); }
		state.council = false;
		if (drawer) { menu.show_commlink(); }
	};
	const submit = (event, data) => {
		if (!state.alive || state.pending != null) { return; }
		const actor = game.get_player().id;
		if (event == 'council_action' && data.action == 'ack') {
			const vote = game.council.view(actor);
			state.resume_turn = vote.proposal == 0 && vote.convener != actor && game.get_player(vote.convener).type == 'computer';
			state.victory = vote.proposal == 1 && vote.winner >= 0;
			state.welcome = vote.proposal == 0 && vote.governor == actor && vote.outcome > 0;
		}
		state.pending = {actor: actor, name: event, data: data};
		game.event(event, data);
	};
	const council = #include('council_dialog')(p, show, close, submit);
	const conversation = (view) => {
		const peer = view.peer; const identity = game.get_player(peer).get_faction().identity;
		let title = identity[4] + ' ' + identity[0];
		if (#is_defined(game.diplomacy.policy_input)) {
			const disposition = #js_call('game/diplomacy', 'policy', game.diplomacy.policy_input(game.get_player().id, peer)).disposition;
			title += '   ' + disposition;
		}
		if (view.stage == 'incoming') { title = 'Communications Officer'; }
		if (view.stage == 'commerce') { title = 'Commerce'; }
		const flags = game.diplomacy.flags(game.get_player().id, peer);
		const status = text.relationship(flags);
		const leader = identity[4] + ' ' + identity[0];
		const message = view.stage == 'incoming' ? leader + ' of ' + identity[1] : text.message(game, view) + (status == '' ? '' : '     ' + status);
		const choices = view.choices; const rows = [];
		if (#sizeof(choices) > 1) { for (action of choices) { rows :+ text.choice(game, view, action); } }
		const consult = view.stage == 'barter' || view.stage == 'appeal';
		if (consult) { rows :+ 'Consult Datalinks'; }
		if (view.stage == 'incoming') { rows :+ 'Display faction leader profile'; }
		const confirm = (index) => {
			if (view.stage == 'incoming' && index == #sizeof(choices)) {
				const back = (unused) => { conversation(game.diplomacy.view(game.get_player().id)); };
				show({id:'faction_leader_profile',title:leader,message:identity[1],rows:[],
					buttons:[{label:'Back',run:back}],escape:back});
				return;
			}
			if (consult && index == #sizeof(choices)) {
				const definitions = game.get('technology_rules'); const details = [];
				if (#is_defined(definitions)) {
					for (id of [view.requested_tech,view.offered_tech]) {
						if (id >= 0 && id < #sizeof(definitions)) {
							const entry = definitions[id]; let prerequisites = '';
							for (required of entry.prerequisites) {
								if (required >= 0) { prerequisites += (prerequisites == '' ? '' : ', ') + definitions[required].name; }
							}
							details :+ (entry.name + (prerequisites == '' ? '' : '   Requires ' + prerequisites));
						}
					}
				}
				const back = (unused) => { conversation(game.diplomacy.view(game.get_player().id)); };
				show({id:'negotiation_datalinks',title:'Datalinks',message:'Research under discussion',rows:details,
					buttons:[{label:'Back',run:back}],escape:back});
				return;
			}
			if (index >= 0 && index < #sizeof(choices)) {
				submit('diplomacy_action', {peer: peer, action: choices[index] + '', revision: view.revision + 0});
			}
		};
		const model = {id: view.stage, title: title, message: message, rows: rows, buttons: [{label: 'OK', run: confirm}]};
		if (#sizeof(choices) == 1) { model.escape = confirm; }
		show(model);
	};
	const refresh = () => {
		const actor = game.get_player().id;
		if (game.get_turn() < 1) { return; }
		const dip = game.diplomacy.view(actor);
		if (dip.stage != 'closed') { conversation(dip); return; }
		const vote = game.council.view(actor); state.council_revision = vote.revision;
		if (vote.phase == 'result') {
			state.victory = vote.proposal == 1 && vote.winner >= 0;
			state.welcome = vote.proposal == 0 && vote.governor == actor && vote.outcome > 0;
		}
		if (vote.phase == 'notice') { state.council = false; council.incoming(vote); return; }
		if (vote.phase != 'idle') { state.council = true; council.board(vote); return; }
		if (state.victory) {
			state.victory = false;
			const leader = game.get_player(vote.winner).get_faction().identity[0];
			const year = #to_string(vote.year);
			const memorial = (i) => {
				show({id: 'memorial', title: 'Faction Memorial', message: leader + ' • MY ' + year, rows: [],
					buttons: [{label: 'Close', run: (j) => { close(false); if (#is_defined(p.modules.endgame)) { p.modules.endgame.open('diplomatic',game.victory.view()); } }}]});
			};
			const chronicle = (i) => {
				show({id: 'chronicle', title: 'Memorial Chronicle', message: 'MY ' + year + '    ' + leader + ' unifies all of Planet under the ' + game.get_player(vote.winner).get_faction().identity[3] + ' banner.', rows: [],
					buttons: [{label: 'Back', run: memorial}], escape: memorial});
			};
			show({id: 'victory', title: 'Diplomatic Victory!', message: '', lines: ['All factions unite behind you as Supreme Leader! Planet is yours!', 'Congratulations!'], rows: [],
				buttons: [{label: 'OK', run: chronicle}]});
		} else if (state.welcome) {
			state.welcome = false;
			const done = (i) => { close(!state.resume_turn); if (state.resume_turn) { state.resume_turn = false; game.event('complete_turn', {}); } };
			council.welcome(done);
		} else if (state.resume_turn) {
			state.resume_turn = false; close(false); game.event('complete_turn', {});
		} else { close(state.council); }
	};
	owner.listen(game, 'incoming_contact', () => { refresh(); });
	owner.listen(game, 'event_result', (e) => {
		if (e.name == 'complete_turn' && e.success && game.council.revision() != state.council_revision) { refresh(); return; }
		if (e.name != 'diplomacy_action' && e.name != 'council_action') { return; }
		const pending = state.pending;
		if (pending != null && pending.actor == e.caller && pending.name == e.name && e.data == pending.data) {
			state.pending = null;
			if (!e.success) { state.welcome = false; state.victory = false; state.resume_turn = false; refresh(); p.process_message('The request could not be completed.'); return; }
		}
		refresh();
	});
	if (#is_defined(game.get_settings) && game.get_settings().local.network_type != 'none') {
		// Native result delivery is local. Notice ballots and peer votes from
		// other clients without rebuilding the local picker while it is in use.
		owner.timer(250, () => {
			if (game.get_turn() > 0 && state.pending == null && state.council_revision != game.council.revision()) { refresh(); }
			return state.alive;
		});
	}
	owner.on('remove', () => { state.alive = false; state.pending = null; });
	const report = (actor, peer) => {
		const intelligence = game.diplomacy.allied_report(actor, peer);
		const title = game.get_player(peer).get_faction().identity[2] + ' Intelligence';
		const page = (bases) => {
			const rows = [];
			if (bases) {
				for (base of intelligence.bases) {
					rows :+ (base.name + '   Population ' + #to_string(base.population) + '   ' + base.project + '   ' + #to_string(base.minerals) + ' minerals');
				}
			} else {
				for (unit of intelligence.units) {
					rows :+ (unit.definition + '   (' + #to_string(unit.x) + ', ' + #to_string(unit.y) + ')');
				}
			}
			const done = (i) => { close(true); };
			show({id: bases ? 'allied_bases' : 'allied_units', title: title, message: bases ? 'Base production' : 'Unit positions', rows: rows,
				buttons: [{label: 'OK', run: done}, {label: bases ? 'Units' : 'Bases', run: (i) => { page(!bases); }}], escape: done});
		};
		page(true);
	};
	const draw = (drawer, contacts) => {
		if (#is_defined(drawer.controls)) { drawer.controls.remove(); }
		drawer.controls = drawer.el.panel({left: 3, right: 3, top: 3, bottom: 3});
		const controls = drawer.controls;
		let index = 0; let reports = false; const actor = game.get_player().id;
		for (contact of contacts) {
			const peer = contact; const name = game.get_player(peer).get_faction().identity[0];
			const flags = game.diplomacy.flags(actor, peer); const status = text.relationship(flags);
			const intelligence = flags % 2 == 1 || (flags / 4096) % 2 == 1;
			if (intelligence) {
				reports = true;
				const info = controls.button({class: 'game-menu-item', align: 'top right', right: 2, width: 52, top: 3 + index * 19, text: 'Report'});
				info.on('click', () => {
					if (state.alive && drawer.is_open && drawer.controls == controls && state.pending == null) { report(actor, peer); }
					return true;
				});
			}
			const research = #is_defined(p.modules.research_channel) && (flags / 8) % 2 == 1;
			const margin = intelligence ? 56 : 2;
			if (research) {
				const button = controls.button({class: 'game-menu-item', align: 'top right', right: margin, width: 65, top: 3 + index * 19, text: 'Research'});
				button.on('click', () => {
					if (state.alive && drawer.is_open && drawer.controls == controls && state.pending == null && !game.diplomacy.view(actor).sunspots) {
						menu.close_all(); p.modules.research_channel.open(peer,0,false);
					}
					return true;
				});
			}
			const row = controls.button({class: 'game-menu-item', left: 2, right: research ? margin + 67 : margin, top: 3 + index * 19, textalign: 'left center', text: name + (status == '' ? '' : '   ' + status)});
			row.on('click', () => {
				if (state.alive && drawer.is_open && drawer.controls == controls && state.pending == null) {
					const current = game.diplomacy.view(actor);
					if (current.sunspots == true) { council.notice('Sunspot activity has interrupted long-range communications.'); return true; }
					if ((flags / 8) % 2 == 0) { council.notice('This comm frequency is unknown.'); return true; }
					if (current.stage == 'closed') { submit('diplomacy_action', {peer: peer, action: 'open', revision: current.revision}); }
					else { conversation(current); }
				}
				return true;
			});
			index++;
		}
		drawer.el.width = (#is_defined(p.modules.research_channel) && #sizeof(contacts) > 0) ? (reports ? 297 : 230) : (reports ? 230 : menu.menu_width);
		const vote = game.council.view(actor);
		let weight = 0;
		for (seat of vote.seats) { if (seat.id == actor) { weight = seat.weight + 0; } }
		const call = controls.button({class: 'game-menu-item', left: 2, right: 2, bottom: 19, align: 'bottom', text: 'Council'});
		call.on('click', () => {
			if (state.alive && drawer.is_open && drawer.controls == controls && state.pending == null) {
				state.council = true;
				const latest = game.council.view(actor);
				if (game.diplomacy.view(actor).sunspots == true) { council.notice('Sunspot activity has interrupted long-range communications.'); }
				else if (latest.phase == 'idle') { council.agenda(); } else { refresh(); }
			}
			return true;
		});
		controls.text({class: 'game-popup-text', align: 'bottom center', bottom: 0, text: 'Votes: ' + #to_string(weight), font: 'arialnb.ttf:14'});
	};
	menu.draw_contacts = draw;
	if (#is_defined(menu.headers)) { menu.faction_editor = #include('diplomacy_editor')(p, show, close); }
	// Restore any active, serialized session when the game UI is recreated.
	refresh();
};
