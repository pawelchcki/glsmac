return (p, owner) => {
	let cover = null; let form = null; let saved_form = null; let banner = null;
	let current_slot = null; let current_turn = null; let verify = null;
	const clear = () => {
		verify = null;
		if (form != null) { form.remove(); form = null; }
		if (cover != null) { cover.remove(); cover = null; }
	};
	let refresh = null;
	const show = (seat) => {
		current_slot = seat.slot; current_turn = seat.turn;
		cover = p.root.window({left: 0, right: 0, top: 0, bottom: 0, header_height: 0,
			background: 'black', blocker: 'black', zindex: 0.99});
		cover.on('keydown', () => { return true; });
		form = cover.panel({class: 'default-panel', align: 'center', width: 674, height: 250});
		const caption = form.text({class: 'popup-text', align: 'top center', top: 5, text: 'HOTSEAT/EMAIL MULTIPLAYER'});
		const title = form.text({class: 'popup-text', align: 'top center', top: 51, text: 'NEXT PLAYER TURN'});
		const leader = form.text({class: 'popup-text', align: 'top center', top: 91, text: #uppercase(seat.leader)});
		const scenario = p.game.get('scenario_settings');
		const dogpile = #typeof(scenario) == 'Object' && scenario.stock == 'dogpile';
		const displayed_year = dogpile && seat.turn == 1 ? 0 : p.game.get_year();
		const year = form.text({class: 'popup-text', align: 'top center', top: 131, text: 'MISSION YEAR ' + #to_string(displayed_year)});
		const prompt = seat.protected ? 'ENTER PASSWORD:' : 'SET PASSWORD OR PRESS ENTER:';
		const label = form.text({class: 'popup-text', left: 10, top: 182, text: prompt});
		const field = form.input({class: 'popup-input', left: seat.protected ? 127 : 230, right: 8, top: 182, height: 20, max_length: 64, password: true, value: ''});
		let save = null; let ok = null; let cancel = null;
		const verify_form = (enabled) => {
			field.value = '';
			if (enabled) {
				caption.text = 'PASSWORD'; title.text = 'PLEASE VERIFY NEW PASSWORD'; title.top = 32;
				leader.hide(); year.hide(); label.text = 'PASSWORD:'; label.top = 63;
				field.left = 86; field.top = 62; save.hide(); ok.left = 6; ok.top = 95; cancel.show();
			} else {
				verify = null; caption.text = 'HOTSEAT/EMAIL MULTIPLAYER'; title.text = 'NEXT PLAYER TURN'; title.top = 51;
				leader.show(); year.show(); label.text = prompt; label.top = 182;
				field.left = seat.protected ? 127 : 230; field.top = 182; save.show(); ok.left = 339; ok.top = 215; cancel.hide();
			}
		};
		const submit = () => {
			if (form == null || saved_form != null) { return true; }
			const value = #typeof(field.read_secret) == 'Callable' ? field.read_secret() : field.value;
			const next = #js_call('ui/hotseat','submitPassword',{schema:1,passwordSet:seat.protected,entered:value != '',verifying:verify != null,matches:value == verify});
			if (next.action == 'confirm') {
				verify = value; verify_form(true); return true;
			}
			if (next.action == 'reselect') { field.select_all(); return true; }
			if (p.game.reveal_hotseat(seat.slot, seat.turn, value)) {
				clear();
				if (dogpile) { #include('dogpile_seat')(p,seat); }
			}
			else { field.select_all(); }
			return true;
		};
		save = form.button({class: 'popup-button', left: 6, top: 215, width: 327, height: 20, text: 'Save and Exit'});
		save.on('click', () => {
			if (verify != null || saved_form != null) { return true; }
			form.hide(); cover.zindex = 0.94;
			let suggested = ''; let first = true;
			for (word of #split(seat.leader, ' ')) {
				if (!first) { suggested += (suggested == '' ? '' : ' ') + word; }
				first = false;
			}
			const draft = dogpile ? 'Scenario.SAV' : suggested + ', ' + #to_string(p.game.get_year()) + '.SAV';
			saved_form = #include('save_game')(p, draft, (saved) => {
				saved_form = null;
				if (saved != null) { p.glsmac.exit(); }
				else { cover.zindex = 0.99; form.show(); }
			}, true, dogpile);
			return true;
		});
		ok = form.button({class: 'popup-button', left: 339, top: 215, width: 327, height: 20, text: 'OK'});
		ok.on('click', submit);
		cancel = form.button({class: 'popup-button', left: 339, top: 95, width: 327, height: 20, text: 'Cancel'});
		cancel.hide(); cancel.on('click', () => { verify_form(false); return true; });
		field.on('input', submit);
		form.on('keydown', (e) => { if (e.code == 'ENTER' && e.modifiers == {}) { return submit(); } return true; });
	};
	const clear_banner = () => { if (banner != null) { banner.remove(); banner = null; } };
	refresh = (event) => {
		const seat = p.game.get_hotseat_handoff();
		if (seat == null) { clear(); clear_banner(); return; }
		if (!seat.covered) {
			const was_covered = cover != null;
			clear();
			if (#is_defined(event) && event.status == 'turn_complete') {
				if (banner == null || was_covered) {
					clear_banner();
					const text = was_covered ? 'MISSION YEAR ' + #to_string(p.game.get_year()) + ': NO UNITS NEED NEW ORDERS. PRESS ENTER FOR NEXT TURN.' :
						'ALL UNITS HAVE MOVED. PRESS ENTER FOR NEXT TURN.';
					banner = p.root.text({align: 'bottom center', bottom: 230, class: 'popup-text', text: text});
				}
			} else { clear_banner(); }
			return;
		}
		clear_banner();
		if (cover == null || current_slot != seat.slot || current_turn != seat.turn) { clear(); show(seat); }
	};
	owner.listen(p.game, 'turn_status', refresh);
	owner.listen(p.game, 'event_result', (event) => {
		if (event.success && event.name == 'unit_hold') {
			const seat = p.game.get_hotseat_handoff();
			if (seat != null && !seat.covered && event.caller == seat.slot && !p.game.um.has_ready_unit(seat.slot)) {
				refresh({status: 'turn_complete'});
			}
		}
	});
	owner.on('remove', () => { clear(); clear_banner(); });
	refresh();
};
