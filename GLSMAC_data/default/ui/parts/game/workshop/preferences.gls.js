const service = #include('../../../../game/workshop');
return (p, on_close) => {
	const player = p.game.get_player(); const turn = p.game.get_turn(); const stored = service.state(p.game, player);
	const has_autosave = #typeof(p.game.get_autosave) == 'Callable';
	let autosave = has_autosave ? p.game.get_autosave() : false;
	let odds = p.game.get('combat_odds') == true; let design = stored.autoDesign; let prune = stored.autoPrune; let closed = false;
	const w = p.ui.root.window({class: 'default-panel', align: 'center', width: 440, height: 255, header_height: 0, zindex: 0.97, blocker: 'rgba(0,0,0,100)'});
	const close = () => { if (!closed) { closed = true; w.remove(); on_close(); } };
	w.text({class: 'base-screen-frame-title', align: 'top center', top: 10, text: 'PREFERENCES'});
	const toggle = (top, label, value, cb) => {
		const b = w.button({class: 'game-popup-button', text: label, align: 'top left', left: 18, top: top, width: 402, height: 24});
		b.active = value;
		b.on('click', () => { if (!closed) { b.active = !b.active; cb(b.active); } return true; });
	};
	toggle(44, 'Design units automatically', design, (v) => { design = v; });
	toggle(73, 'Auto-prune obsolete units', prune, (v) => { prune = v; });
	toggle(102, 'Confirm odds before attacking', odds, (v) => { odds = v; });
	const can_pause = #typeof(p.game.set_auto_end_turn) == 'Callable' && p.game.get_settings().local.game_mode == 'single';
	let pause = false;
	if (can_pause) {
		pause = !p.game.get_opening_state().automatic_end_turn;
		toggle(131, 'Pause at end of turn.', pause, (v) => { pause = v; });
	}
	if (has_autosave) { toggle(160, 'Autosave Each Turn', autosave, (v) => { autosave = v; }); }
	const save = () => {
		const current = !closed && p.game.get_player().id == player.id && p.game.get_turn() == turn;
		close();
		if (current && can_pause) { p.game.set_auto_end_turn(!pause); }
		if (current && has_autosave && p.game.get_autosave() != autosave) { p.game.set_autosave(autosave); }
		if (current && odds != (p.game.get('combat_odds') == true)) {
			p.game.event('combat_response',{action:'preference',odds:odds});
		}
		if (current && (design != stored.autoDesign || prune != stored.autoPrune)) {
			p.game.event('workshop_design', {action: 'preferences', autoDesign: design, autoPrune: prune, expected: stored});
		}
	};
	w.button({class: 'game-popup-button', text: 'OK', left: 18, top: 200, width: 198, height: 22}).on('click', () => { save(); return true; });
	w.button({class: 'game-popup-button', text: 'CANCEL', left: 221, top: 200, width: 198, height: 22}).on('click', () => { close(); return true; });
	w.on('keydown', (e) => {
		if (e.modifiers == {}) {
			if (e.code == 'ESCAPE') { close(); } else if (e.code == 'ENTER') { save(); }
		}
		return true;
	});
	w.listen(p.game, 'turn', close);
	return {close: close};
};
