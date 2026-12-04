// The native save API validates the basename, serializes the live world and
// atomically publishes the archive. Keep the text editor open on write errors.
return (p, previous, on_close, exit_after_save) => {
	const owner = p.game.get_player().id; const turn = p.game.get_turn();
	const s = {modal: null}; s.ui = p.ui;
	const frame = p.ui.root.window({class: 'default-panel', align: 'center', width: 470, height: 170, header_height: 0,
		zindex: 0.96, blocker: 'rgba(0,0,0,120)'});
	if (#is_defined(frame.presentation_role)) { frame.presentation_role('dialog', 'game.save'); }
	let closed = false; let saved = null;
	s.live = () => { return !closed && p.game.get_player().id == owner && p.game.get_turn() == turn; };
	const dialogs = #include('workshop/modal')(s);
	const close = () => {
		if (!closed) { closed = true; dialogs.close(); frame.remove(); on_close(saved); }
	};
	frame.text({class: 'base-screen-frame-title', align: 'top center', top: 10, text: 'SAVE GAME'});
	frame.text({class: 'base-screen-frame-text-important', align: 'top left', left: 15, top: 50, text: 'Filename:'});
	const field = frame.input({class: 'popup-input', left: 85, top: 44, width: 365, height: 25, max_length: 255, value: previous});
	const error_line = frame.text({class: 'base-screen-frame-text-important', left: 15, top: 85, text: ''});
	const save = (name, overwrite) => {
		if (!s.live() || s.modal != null || saved != null) { return; }
		try { saved = p.game.save_game(name, overwrite); } catch { : (err) => { error_line.text = err.reason; } }
		if (saved != null) {
			if (exit_after_save == true) { close(); }
			else { dialogs.notice('SAVE GAME', ['Game saved as ' + saved + '.'], close); }
		}
	};
	const submit = () => {
		if (!s.live() || s.modal != null || saved != null) { return; }
		const name = field.value; let exists = null;
		try { exists = p.game.has_save(name); } catch { : (err) => { error_line.text = err.reason; } }
		if (exists == null) { return; }
		if (exists) {
			dialogs.confirm('SAVE GAME', ['Replace the existing save file ' + name + '?'], 'Replace file.', () => { save(name, true); });
		} else { save(name, false); }
	};
	field.on('input', () => { submit(); return true; });
	frame.button({class: 'game-popup-button', text: 'SAVE', left: 15, top: 128, width: 213, height: 22}).on('click', () => { submit(); return true; });
	frame.button({class: 'game-popup-button', text: 'CANCEL', left: 237, top: 128, width: 213, height: 22}).on('click', () => { if (s.modal == null) { close(); } return true; });
	frame.on('keydown', (e) => {
		if (s.modal == null && e.modifiers == {}) {
			if (e.code == 'ESCAPE') { close(); } else if (e.code == 'ENTER') { submit(); }
		}
		return true;
	});
	frame.listen(p.game, 'turn', close);
	return {close: close};
};
