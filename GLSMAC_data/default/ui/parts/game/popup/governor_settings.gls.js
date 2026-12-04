const governor = #include('../../../../game/base_governor');
const names = [
	'Governor is active', 'Allow multiple priorities or no priorities', 'Fully automate new units',
	'Manage citizens and specialists', 'Manage production', 'Produce scout and exploration units',
	'Produce land combat units', 'Produce naval combat units', 'Produce air combat units',
	'Produce land defense units', 'Produce air defense units', 'Produce prototypes', 'Produce transports',
	'Produce probe teams', 'Produce terraformers', 'Produce colony pods', 'Produce base facilities',
	'Produce secret projects', 'Hurry production',
];
return (ui, title, initial, valid, submit, closed) => {
	const w = ui.root.window({class: 'default-panel', align: 'center', width: 670, height: 493,
		header_height: 0, zindex: 0.99, blocker: 'rgba(0,0,0,90)'});
	w.text({class: 'game-popup-text', align: 'top center', top: 5, text: title});
	let draft = initial; let alive = true;
	const close = () => { if (alive) { alive = false; w.remove(); closed(); } };
	const finish = () => { if (alive && valid()) { close(); submit(draft); } };
	const rows = []; let power = 1;
	for (let i = 0; i < #sizeof(names); i++) {
		const index = i; const bit = power; power *= 2;
		const b = w.button({class: 'game-popup-button', text: names[i], left: 7, right: 7, top: 33 + 22 * i, height: 20});
		b.active = governor.enabled(draft, i);
		b.on('click', () => {
			if (alive && valid()) {
				draft = governor.enabled(draft, index) ? draft - bit : draft + bit;
				b.active = governor.enabled(draft, index);
			}
			return true;
		});
		rows :+ b;
	}
	const ok = w.button({class: 'game-popup-button', text: 'OK', left: 6, width: 325, bottom: 5, align: 'bottom left'});
	const cancel = w.button({class: 'game-popup-button', text: 'Cancel', right: 6, width: 325, bottom: 5, align: 'bottom right'});
	ok.on('click', () => { finish(); return true; }); cancel.on('click', () => { close(); return true; });
	w.on('keydown', (e) => {
		if (e.modifiers == {}) { if (e.code == 'ESCAPE') { close(); } if (e.code == 'ENTER') { finish(); } }
		return true;
	});
	const result = {close: close}; result.rows = rows; result.ok = ok; result.cancel = cancel; return result;
};
